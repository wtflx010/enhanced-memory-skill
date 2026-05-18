---
name: enhanced-memory
description: >
  增强版记忆检索系统。对 memory_search 的结果进行两遍精排：
  1. temporal-rag: 时间感知排序（新记忆优先，旧记忆降权，过期删除）
  2. FlashRank: 交叉编码器相关度重排序（MultiBERT 多语言模型）
  支持实时对话记忆写入，在对话中自动记录关键事件到 daily memory 文件。
  当用户问起"之前的事"、"刚才做了什么"、"历史记录"、"之前安装过什么"时使用。
user-invokable: true
allowed-tools:
  - Read
  - Write
  - Edit
  - Execute
---

# Enhanced Memory Skill

增强版记忆检索系统，解决两个核心问题：
1. **新旧不分** → 时间感知排序，新记忆权重更高
2. **相关度不准** → 交叉编码器精排，结果更准

## 文件结构

```
skills/enhanced-memory/
├── SKILL.md               ← 本文件（技能说明）
└── memory_enhancer.py     ← 核心代码
```

## 使用方法

### 1. 增强记忆搜索

当需要查找历史信息时，先调用 `memory_search` 获取原始结果，
然后用本模块做二次精排：

```python
from skills.enhanced_memory.memory_enhancer import enhance_memory

# 1. 原始搜索
raw = memory_search(query)

# 2. 增强排序
results = enhance_memory(query, raw, top_k=5)

# 3. 用 results 代替 raw 来回答问题
```

### 2. 实时记忆写入

**每次完成重要操作后，必须调用此功能写入记忆！**

```python
from skills.enhanced_memory.memory_enhancer import log_event

log_event(
    category="项目部署",
    title="安装了 FlashRank",
    detail="FlashRank v0.2.10 + MultiBERT模型(161MB)，从hf-mirror.com下载"
)
```

这会自动追加到今天 `memory/YYYY-MM-DD.md` 文件中。

### 需要写入记忆的场景

| 场景 | 示例 |
|:----|------|
| ✅ 安装/部署项目 | 安装FlashRank、部署某个服务 |
| ✅ 做出重要决策 | 技术选型、策略变更 |
| ✅ 获取关键信息 | 用户偏好、项目数据 |
| ✅ 完成任务 | 生成报告、完成配置 |
| ✅ 经验教训 | 踩坑记录、可复用方案 |

## 技术实现

### 排序流程

```
用户提问
  ↓
memory_search(query) → top20原始结果
  ↓
temporal-rag → 按时间打分（新记忆↑ 旧记忆↓）
  ↓
FlashRank → 交叉编码器相关度重排序
  ↓
综合分 = FlashRank×0.5 + temporal_score×0.5
  ↓
返回增强排序后的 top5
```

### 依赖

- `flashrank` (pip 已安装 v0.2.10)
- `temporal_rag.py` (单文件，零外部依赖)
- `memory_enhancer.py` (本技能核心)

### 模型

- 重排序: `ms-marco-MultiBERT-L-12` (161MB, 支持中文)
- 缓存位置: `/tmp/ms-marco-MultiBERT-L-12/`
- 下载源: `hf-mirror.com` (国内镜像)
