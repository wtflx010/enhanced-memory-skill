#!/usr/bin/env python3
"""
memory_enhancer.py — 增强版记忆检索 + 实时记忆写入
==============================================
为 QwenPaw Agent 提供两重记忆增强：
  P0: 实时对话记忆写入 — 完成操作后自动记录到 daily memory
  P2: 增强记忆搜索 — temporal-rag 时间排序 + FlashRank 相关度重排序

安装:
  pip install flashrank
  
使用方法:
  from memory_enhancer import enhance_memory, log_event
  
  # 增强搜索
  raw = memory_search("你的问题")
  results = enhance_memory("你的问题", raw)
  
  # 实时记忆
  log_event("项目部署", "安装了某某", "详细信息")
"""
import os, re, sys
from datetime import datetime, timedelta
from typing import Optional

# ── 配置（可覆盖） ──
# 可通过环境变量或直接修改来配置
WORKSPACE_DIR = os.environ.get(
    "QWENPAW_WORKSPACE",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
)
LOG_MEMORY_DIR = os.environ.get(
    "MEMORY_DIR",
    os.path.join(WORKSPACE_DIR, "memory")
)

# ── temporal-rag（优先同级目录，其次是外层） ──
_temporal_rag_paths = [
    os.path.join(os.path.dirname(__file__), "temporal-rag"),  # 和本技能同级
    os.path.join(os.path.dirname(__file__), "..", "..", "temporal-rag"),  # 工作目录下
    os.path.join(os.path.dirname(__file__), "..", "temporal-rag"),
]
for p in _temporal_rag_paths:
    if os.path.isdir(p):
        sys.path.insert(0, p)
        break
else:
    print("⚠️ temporal-rag 未找到，请确保 temporal_rag.py 在可导入路径中")

from temporal_rag import TemporalConfig, DocumentKind

# ── FlashRank ──
from flashrank import Ranker, RerankRequest


# ╔══════════════════════════════════════════════════════════════╗
# ║  P0: 实时对话记忆写入                                        ║
# ╚══════════════════════════════════════════════════════════════╝

def log_event(category: str, title: str, detail: str = ""):
    """
    写入一条结构化的记忆条目到今天的 memory 文件。
    
    用法:
        log_event("项目部署", "安装了 FlashRank", 
                  "FlashRank v0.2.10, MultiBERT模型已缓存")
    """
    today = datetime.now().strftime("%Y-%m-%d")
    memory_file = os.path.join(LOG_MEMORY_DIR, f"{today}.md")
    timestamp = datetime.now().strftime("%H:%M")
    
    entry = f"\n### {timestamp} [{category}] {title}"
    if detail:
        entry += f"\n{detail}"
    
    os.makedirs(LOG_MEMORY_DIR, exist_ok=True)
    if not os.path.exists(memory_file):
        with open(memory_file, "w", encoding="utf-8") as f:
            f.write(f"# Session Memory {today}\n\n")
    
    with open(memory_file, "a", encoding="utf-8") as f:
        f.write(entry + "\n")
    
    print(f"📝 记忆已记录: [{category}] {title}")


# ╔══════════════════════════════════════════════════════════════╗
# ║  P2: 增强记忆搜索                                            ║
# ╚══════════════════════════════════════════════════════════════╝

class EnhancedMemorySearch:
    """增强版记忆搜索，对 memory_search 的结果做两遍精排"""
    
    def __init__(self, model_name: str = "ms-marco-MultiBERT-L-12"):
        try:
            self.reranker = Ranker(model_name=model_name)
        except Exception:
            os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
            self.reranker = Ranker(model_name=model_name)
    
    def _parse_date_from_path(self, path: str) -> Optional[datetime]:
        m = re.search(r'(\d{4})-(\d{2})-(\d{2})', path)
        if m:
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return None
    
    def _get_document_kind(self, snippet: str) -> DocumentKind:
        text = snippet.lower()
        if any(kw in text for kw in ["已更新", "更新为", "新版本", "升级", "已修改"]):
            return DocumentKind.VERSIONED
        if any(kw in text for kw in ["还剩", "截止", "限时", "临时", "通知"]):
            return DocumentKind.EVENT
        return DocumentKind.STATIC
    
    def search(self, query: str, raw_results: list, top_k: int = 5) -> list:
        if not raw_results:
            return []
        time_scored = self._apply_temporal_scoring(query, raw_results)
        return self._apply_flashrank_rerank(query, time_scored, top_k)
    
    def _apply_temporal_scoring(self, query: str, results: list) -> list:
        now = datetime.now()
        ages = []
        for r in results:
            doc_date = self._parse_date_from_path(r.get("path", "")) or now
            kind = self._get_document_kind(r.get("snippet", ""))
            age = (now - doc_date).total_seconds() / 86400
            ages.append((r, age, kind))
        
        max_age = max((a for _, a, _ in ages if a > 0), default=1)
        min_age = min((a for _, a, _ in ages), default=0)
        
        for r, age, kind in ages:
            ts = 1.0 if max_age == min_age else 1.0 - (age - min_age) / (max_age - min_age)
            if kind == DocumentKind.EVENT:
                ts = min(ts * 1.2, 1.0)
            elif kind == DocumentKind.VERSIONED:
                ts = min(ts * 1.1, 1.0)
            r["temporal_score"] = round(ts, 4)
        return results
    
    def _apply_flashrank_rerank(self, query: str, results: list, top_k: int) -> list:
        passages = [
            {"id": str(i), "text": r.get("snippet", "")[:500],
             "meta": {"path": r.get("path", ""), "temporal_score": r.get("temporal_score", 0.5)}}
            for i, r in enumerate(results)
        ]
        if not passages:
            return results
        
        reranked = self.reranker.rerank(RerankRequest(query=query, passages=passages))
        indexed = {str(i): r for i, r in enumerate(results)}
        enhanced = []
        
        for rank, item in enumerate(reranked):
            orig = indexed.get(item["id"])
            if not orig:
                continue
            flash = float(item["score"])
            temp = float(orig.get("temporal_score", 0.5))
            enhanced_score = flash * 0.5 + temp * 0.5
            if flash < 0.01 and temp > 0.8:
                enhanced_score = flash * 0.3 + temp * 0.2
            enhanced.append({**orig, "flashrank_score": round(flash, 4),
                             "temporal_score": round(temp, 4),
                             "enhanced_score": round(enhanced_score, 4), "rank": rank + 1})
        
        enhanced.sort(key=lambda x: x["enhanced_score"], reverse=True)
        return enhanced[:top_k]


# ── 便捷函数 ──
_searcher = None

def get_searcher():
    global _searcher
    if _searcher is None:
        _searcher = EnhancedMemorySearch()
    return _searcher

def enhance_memory(query: str, raw_results: list, top_k: int = 5) -> list:
    return get_searcher().search(query, raw_results, top_k)


if __name__ == "__main__":
    print("enhanced-memory skill — 为 QwenPaw Agent 提供增强记忆")
    print(f"  工作目录: {WORKSPACE_DIR}")
    print(f"  记忆目录: {LOG_MEMORY_DIR}")
    print(f"  temporal-rag 搜索路径: {_temporal_rag_paths}")
    print()
    print("用法:")
    print("  from memory_enhancer import enhance_memory, log_event")
    print("  results = enhance_memory(query, memory_search(query))")
    print('  log_event("分类", "标题", "详情")')
