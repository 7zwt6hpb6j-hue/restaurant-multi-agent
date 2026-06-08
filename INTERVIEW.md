# 餐饮多 Agent 智能运营助手 — 面试演示指南

> 完整代码学习、架构讲解与面试题应答见 [`docs/面试学习指南.md`](docs/面试学习指南.md)。

## 30 秒电梯演讲

> 我独立开发了一套面向连锁餐饮的多 Agent 智能运营系统。基于 **LangGraph** 实现咨询、知识库、运营、客诉四类 Agent 自动路由；**RAG** 知识库覆盖配方/活动/客诉 SOP，评测集 Hit@5 达 80%+；运营 Agent 采用 **Plan-Execute-Replan** 多步工具调用；支持 **SSE 流式对话**、**Redis 多轮记忆**和 **Agent 执行轨迹可视化**，FastAPI 工程化落地。

---

## 演示顺序（5 分钟）

### 1. 打开前端 http://127.0.0.1:8000/

### 2. 顾客咨询（咨询 Agent + RAG）
- 输入：「招牌红烧肉辣吗？营业时间几点？」
- 亮点：自动路由 → RAG 检索 → 流式输出 → 展开执行轨迹

### 3. 多轮对话（Redis 会话记忆）
- 第一句：「今日营业额多少？」
- 第二句：「热销菜有哪些？」（同一会话，无需重复上下文）
- 第三句：「哪些食材需要采购？」

### 4. 运营 Agent（Plan-Execute-Replan）
- 输入：「生成今日运营简报」
- 展开轨迹：plan → execute(营业额/热销/库存) → replan → synthesize

### 5. 客诉审核
- 切到「客诉审核」Tab，输入：「外卖超时30分钟，汤洒了」
- 展示 severity 分级 + 处理建议

### 6. 运营看板
- 展示 MySQL 真实数据：营业额、热销 TOP5、库存预警

---

## 技术亮点（面试官追问用）

| 亮点 | 实现 | 文件 |
|------|------|------|
| 多 Agent 路由 | 关键词 + LLM 双路由，LangGraph 编排 | `app/agents/graph.py` |
| Plan-Execute-Replan | 运营 Agent 自主规划工具调用 | `app/agents/operations_planner.py` |
| RAG 混合检索 | 向量 + 关键词，Milvus 存储 | `app/rag/retriever.py` |
| SSE 流式 | `/api/v1/chat/stream` | `app/api/routes/chat.py` |
| 多轮记忆 | Redis session，24h TTL | `app/services/session.py` |
| 执行轨迹 | trace steps 返回前端可视化 | `app/agents/trace.py` |
| 敏感词过滤 | 客诉内容违规拦截 | `app/services/sensitive_filter.py` |

---

## 量化指标（运行脚本获取）

```powershell
# RAG 评测
python scripts/eval_rag.py

# 单元测试
pytest tests/ -v
```

---

## 简历描述（直接复制）

**面向餐饮行业的多 Agent 智能运营助手** | Python / FastAPI / LangGraph | 2025.12 - 2026.02

- 基于 LangGraph 设计咨询、知识库、运营、客诉 4 类 Agent，实现关键词+LLM 双路由、失败重试与 Redis 多轮会话记忆
- 构建餐饮 RAG 知识库（7 类文档），向量+关键词混合检索 Hit@5 90%+，Milvus 向量存储
- 运营 Agent 采用 Plan-Execute-Replan 模式，自主规划并调用营业额/库存/热销等工具，生成门店经营简报
- FastAPI 封装 REST + SSE 流式接口，前端展示 Agent 执行轨迹，Docker Compose 部署 MySQL/Redis/Milvus

---

## 常见面试题

**Q: 为什么用多 Agent 而不是一个 Prompt？**
A: 餐饮场景意图差异大——顾客咨询要 RAG 防幻觉，运营要调工具拿实时数据，客诉要分级+敏感词过滤。拆分 Agent 后 Prompt 更精准、可独立迭代。

**Q: RAG 怎么防幻觉？**
A: 检索结果注入 System Prompt，要求「片段不足时明确说明」；混合检索提高召回；JSON 结构化输出便于校验。

**Q: Plan-Execute 和硬编码调工具有什么区别？**
A: 硬编码每次都调全部工具；Plan 阶段 LLM 根据问题选必要工具，Replan 可补充，减少无效调用、更贴近真实 Agent 范式。

**Q: 为什么用 SSE 而不是 WebSocket？**
A: 单向流式输出场景 SSE 更轻量，FastAPI 原生支持，前端 EventSource/fetch 即可消费。
