# restaurant-multi-agent

面向连锁餐饮的多 Agent 智能运营系统。基于 LangGraph 实现咨询、知识库、运营、客诉四类 Agent 自动路由，支持 RAG 知识检索、Plan-Execute-Replan 运营规划、SSE 流式对话与 Redis 多轮记忆。

## 功能概览

| 模块 | 说明 |
|------|------|
| 咨询 Agent | 顾客问答，结合 RAG 降低幻觉 |
| 知识库 Agent | 餐饮配方、活动、SOP 等文档检索 |
| 运营 Agent | Plan-Execute-Replan，自主调用营业额/库存/热销等工具 |
| 客诉 Agent | 投诉分级、敏感词过滤与处理建议 |
| 运营看板 | MySQL 真实经营数据展示 |

## 技术栈

- **后端**：Python、FastAPI、LangGraph、LangChain
- **存储**：MySQL、Redis、Milvus
- **检索**：向量 + 关键词混合 RAG
- **部署**：Docker Compose（MySQL / Redis / Milvus）

## 快速开始

### 1. 环境要求

- Python 3.10+
- Docker Desktop

### 2. 一键准备（Windows）

```powershell
.\scripts\setup_full.ps1
```

### 3. 配置环境变量

在项目根目录创建 `.env`，至少填写：

```env
LLM_API_KEY=你的API密钥
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
```

### 4. 启动服务

```powershell
# 启动依赖（若未运行）
docker compose up -d

# 启动应用
.\.venv\Scripts\python main.py
```

浏览器访问：

- 前端页面：http://127.0.0.1:8000/
- API 文档：http://127.0.0.1:8000/docs

## 项目结构

```
app/
  agents/       # LangGraph 编排与多 Agent 逻辑
  api/          # REST / SSE 接口
  rag/          # 文档加载、分块、向量检索
  db/           # MySQL 模型与种子数据
  services/     # LLM、会话、缓存等服务
  tools/        # 运营工具函数
static/         # 前端静态资源
scripts/        # 评测、初始化脚本
tests/          # 单元测试
```

## 常用命令

```powershell
# RAG 评测
python scripts/eval_rag.py

# 单元测试
pytest tests/ -v

# 初始化数据与知识库
python scripts/seed_all.py
```

## 演示示例

**顾客咨询**

> 招牌红烧肉辣吗？营业时间几点？

**多轮运营对话**

> 今日营业额多少？ → 热销菜有哪些？ → 哪些食材需要采购？

**运营简报**

> 生成今日运营简报

**客诉审核**

> 外卖超时 30 分钟，汤洒了

## 核心实现

| 能力 | 位置 |
|------|------|
| 多 Agent 路由 | `app/agents/graph.py` |
| Plan-Execute-Replan | `app/agents/operations_planner.py` |
| RAG 混合检索 | `app/rag/retriever.py` |
| SSE 流式对话 | `app/api/routes/chat.py` |
| Redis 多轮记忆 | `app/services/session.py` |
| 执行轨迹 | `app/agents/trace.py` |

## License

个人学习 / 演示项目。
