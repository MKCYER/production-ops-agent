# Production Ops Agent

一个偏生产化的 AI Agent 学习项目：使用 **LangGraph** 编排状态机，通过
**OpenAI-compatible API** 调用本地 **vLLM** 模型，并加入 PostgreSQL checkpoint、
人工审批、安全工具策略、幂等执行、Phoenix/OpenTelemetry 可观测性、评测集、
Docker Compose、Kubernetes 示例和 CI。

> 当前所有运维工具均为 Mock 实现，不会连接或修改真实服务器。接入真实系统前，请先阅读
> [SECURITY.md](SECURITY.md) 并补齐身份认证、权限隔离、审计与持久化幂等机制。

## 能力覆盖

- Agent：规划、工具选择、执行、验证的显式工作流
- Human-in-the-loop：高风险工具在 `interrupt()` 处暂停，由审批 API 使用
  `Command(resume=...)` 恢复
- Memory / Recovery：本地使用内存 checkpoint，生产配置可切换 PostgreSQL
- Local LLM：直接调用本地 vLLM `/v1/chat/completions`
- Gateway：可选 LiteLLM profile，用于统一模型名、重试和路由
- Safety：工具白名单、风险分级、默认 dry-run、禁用破坏性动作、幂等键
- Observability：Phoenix + OpenTelemetry 自动采集 OpenAI 与 LangGraph trace
- Engineering：类型化领域模型、单元测试、离线评测、容器化、K8s 和 GitHub Actions

```mermaid
flowchart TD
    A["FastAPI 请求"] --> B["LangGraph 规划"]
    B --> C{"需要审批？"}
    C -- 否 --> D["安全工具执行"]
    C -- 是 --> E["持久化并暂停"]
    E --> D
    D --> F["结果验证与 Trace"]
```

## 1. 无 GPU 快速运行

规则规划器能在没有模型和 GPU 的环境中跑通完整工作流。

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env
export PLANNER_MODE=rule_based
export CHECKPOINT_BACKEND=memory
uvicorn production_ops_agent.api:app --reload --port 8080
```

另开终端运行：

```bash
python scripts/demo_client.py
```

接口文档：http://localhost:8080/docs

## 2. 接入已有本地 vLLM

假设 vLLM 已在 `http://localhost:8000/v1` 提供 OpenAI-compatible API：

```bash
export PLANNER_MODE=vllm
export VLLM_BASE_URL=http://localhost:8000/v1
export VLLM_API_KEY=local
export VLLM_MODEL=Qwen/Qwen2.5-7B-Instruct
export CHECKPOINT_BACKEND=memory
uvicorn production_ops_agent.api:app --port 8080
```

先确认模型端点：

```bash
curl http://localhost:8000/v1/models
```

模型需要有较好的指令遵循和 JSON 输出能力。如果你的模型在 vLLM 中使用了不同的
served model name，`VLLM_MODEL` 必须与 `/v1/models` 返回值一致。

## 3. Docker Compose

不启动 GPU 服务，只运行 API、PostgreSQL 和 Phoenix：

```bash
docker compose up --build app postgres phoenix
```

由 Compose 启动单 GPU vLLM：

```bash
cp .env.example .env
# 修改 .env 中 VLLM_MODEL 和 HUGGING_FACE_HUB_TOKEN
PLANNER_MODE=vllm docker compose --profile gpu up --build
```

多卡时设置：

```bash
VLLM_TENSOR_PARALLEL_SIZE=2 PLANNER_MODE=vllm \
  docker compose --profile gpu up --build
```

Phoenix UI：http://localhost:6006

可选 LiteLLM 网关：

```bash
docker compose --profile gateway up litellm
```

然后把应用的 `VLLM_BASE_URL` 指向 `http://litellm:4000/v1`，模型名改为
`local-ops-model`。

## 4. API 示例

创建只读诊断：

```bash
curl -s http://localhost:8080/v1/runs \
  -H 'Content-Type: application/json' \
  -d '{
    "objective": "检查 service: payment-api 的错误日志和 CPU 指标",
    "requester": "li-yuqing",
    "dry_run": true
  }'
```

创建需要审批的发布：

```bash
curl -s http://localhost:8080/v1/runs \
  -H 'Content-Type: application/json' \
  -d '{
    "objective": "将 service: payment-api 发布到 v1.4.2",
    "requester": "li-yuqing",
    "dry_run": true
  }'
```

使用返回的 `run_id` 审批并恢复：

```bash
curl -s http://localhost:8080/v1/runs/RUN_ID/approval \
  -H 'Content-Type: application/json' \
  -d '{
    "approved": true,
    "approver": "reviewer",
    "reason": "仅批准 dry-run 演示"
  }'
```

## 5. 测试与评测

```bash
python -m unittest discover -s tests -v
python -m production_ops_agent.evals.runner --cases evals/cases.jsonl
ruff check .
```

评测集验证三个关键约束：应选择的工具、禁止选择的工具、是否需要人工审批。
后续可增加模型版评测、轨迹评测、工具参数准确率和故障恢复测试。

## 6. 目录结构

```text
src/production_ops_agent/
├── agent/          # LangGraph 状态、节点、checkpoint 和运行时
├── evals/          # 离线评测执行器
├── tools/          # 工具注册表与安全 Mock 后端
├── api.py          # FastAPI 接口
├── config.py       # 环境变量配置
├── observability.py
├── planner.py      # 规则规划器与本地 vLLM 规划器
└── policy.py       # 白名单、审批和破坏性动作策略
```

详细设计见 [ARCHITECTURE.md](docs/ARCHITECTURE.md)，针对性学习路径见
[LEARNING_PATH.md](docs/LEARNING_PATH.md)。

## 7. 推送到你的 GitHub

```bash
git init
git add .
git commit -m "feat: bootstrap production ops agent"
git branch -M main
git remote add origin https://github.com/YOUR_NAME/production-ops-agent.git
git push -u origin main
```

提交前建议把 README 中的演示截图、你的实际评测结果和技术取舍补充进去，这三部分最能
证明你不只是调用模型 API，而是理解 Agent 的状态、风险与生产工程。

