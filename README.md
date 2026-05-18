# 🧠 Enhanced Memory Skill — QwenPaw Agent 增强记忆技能

为 [QwenPaw](https://github.com/qwenpaw) AI Agent 提供双重记忆增强：

| 功能 | 说明 |
|:----|------|
| **📝 实时记忆写入 (P0)** | 每次完成操作后自动记录到 daily memory |
| **🔍 增强记忆搜索 (P2)** | 时间感知排序 + 相关度重排序，结果更准 |

## ✨ 效果

```
用户: "之前装了什么项目？"

传统 memory_search 结果（新旧不分）:
  1. 项目A (去年)
  2. 项目B (今天)     ← 可能排后面
  3. 项目C (上个月)

增强后（时间 + 相关度双重排序）:
  #1 项目B (今天)     ✅ 最新 + 最相关 → 排第一
  #2 项目C (上个月)
  #3 项目A (去年)     ← 旧知识自动降权
```

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install flashrank
```

QwenPaw Agent 会自动从 `hf-mirror.com` 下载重排序模型（约 161MB）。

### 2. 部署技能

将 `skills/enhanced-memory/` 目录复制到你的 QwenPaw workspace：

```bash
cp -r skills/enhanced-memory/ /path/to/your/workspace/skills/
```

### 3. 使用

```python
from enhanced_memory.memory_enhancer import enhance_memory, log_event

# 搜索增强
raw = memory_search("你的问题")
results = enhance_memory("你的问题", raw)
# results 已按"相关度 × 时效"排序

# 实时记忆记录
log_event("项目部署", "安装了某某", "详情...")
```

## 🧩 技术架构

```
用户提问
  ↓
memory_search(query) → top20 原始结果
  ↓
temporal-rag → 按时间打分（半衰期可配，默认30天）
  ↓
FlashRank → 交叉编码器重排序（MultiBERT 多语言模型）
  ↓
综合分 = FlashRank × 0.5 + temporal × 0.5
  ↓
返回增强排序后的 top5
```

## 📦 文件结构

```
skills/enhanced-memory/
├── SKILL.md                   ← QwenPaw 技能描述
├── memory_enhancer.py         ← 核心代码
└── temporal-rag/
    └── temporal_rag.py        ← 时间感知排序引擎 (from Emmimal/temporal-rag)
```

## ⚙️ 配置

通过环境变量配置：

| 变量 | 默认值 | 说明 |
|:----|:------|------|
| `QWENPAW_WORKSPACE` | 自动检测 | QwenPaw 工作目录 |
| `MEMORY_DIR` | `{workspace}/memory` | 记忆文件存储目录 |
| `HF_ENDPOINT` | `https://hf-mirror.com` | HuggingFace 镜像地址 |

## 📋 依赖

- [FlashRank](https://github.com/PrithivirajDamodaran/FlashRank) — 交叉编码器重排序
- [temporal-rag](https://github.com/Emmimal/temporal-rag) — 时间感知排序（已内嵌）
- 模型: `ms-marco-MultiBERT-L-12` (161MB, 支持中文)

## 📄 许可

MIT License — 详见 [LICENSE](./LICENSE)
