# Production AI Agent Learning Path

这份路径围绕当前仓库逐层学习。每完成一阶段，都应留下可验证的代码、测试、Trace 或
评测结果，而不只是阅读笔记。

| 阶段 | 重点项目 | 在本仓库中的实践产物 |
|---|---|---|
| 1. 工作流与审批 | [LangGraph](https://github.com/langchain-ai/langgraph) | 增加失败重试节点、拒绝分支测试、checkpoint 恢复演示 |
| 2. 本地推理 | [vLLM](https://github.com/vllm-project/vllm) | 比较 2 个模型的 JSON 合法率、吞吐和 P95 延迟 |
| 3. 模型网关 | [LiteLLM](https://github.com/BerriAI/litellm) | 增加模型 fallback、限流、预算和调用日志 |
| 4. Trace 与评测 | [Phoenix](https://github.com/Arize-ai/phoenix) / [MLflow](https://github.com/mlflow/mlflow) | 展示完整轨迹、失败样本、回归评测看板 |
| 5. 推理服务化 | [KServe](https://github.com/kserve/kserve) | 在 K8s 部署 vLLM，补齐探针、资源限制和弹性策略 |
| 6. Agent 设计对照 | [OpenAI Agents SDK](https://github.com/openai/openai-agents-python) | 对照实现 handoff、guardrail、session 和 tracing |
| 7. 记忆系统 | [Letta / MemGPT](https://github.com/letta-ai/letta) | 区分 checkpoint、短期状态与长期记忆，增加记忆检索评测 |
| 8. 系统化课程 | [AI Agents for Beginners](https://github.com/microsoft/ai-agents-for-beginners) | 将课程中的 planning、tool use、multi-agent 设计映射到本项目 |

## 建议学习顺序

### 第一周：把单 Agent 跑稳

- 用规则规划器跑通只读与审批分支。
- 启动本地 vLLM，记录合法 JSON 比例、首次 token 延迟和总延迟。
- 故意返回未知工具、缺少参数、危险动作，验证策略层能阻断。
- 重启 API 后恢复 PostgreSQL 中等待审批的 run。

### 第二周：建立质量闭环

- 扩充 `evals/cases.jsonl` 到至少 30 条，覆盖正常、模糊、越权和注入请求。
- 增加工具选择准确率、参数完整率、审批召回率和任务成功率。
- 在 Phoenix 中定位失败轨迹，修改 prompt 或策略后跑回归。
- 为每次实验记录模型名、prompt 版本、代码 commit 和评测结果。

### 第三周：走向服务化

- 通过 LiteLLM 增加超时、重试、限流和 fallback。
- 使用 K8s 部署应用和 vLLM，配置 GPU 资源、readinessProbe、滚动升级。
- 压测 API，观测吞吐、P95/P99、GPU 显存、队列长度和错误率。
- 编写故障演练：模型超时、PostgreSQL 短暂不可用、审批重复提交。

## 可写入简历的表述（完成并保留证据后）

> 设计并实现面向运维场景的生产化 AI Agent：基于 LangGraph 构建可恢复状态机与
> Human-in-the-loop 审批流程，通过 OpenAI-compatible API 接入本地 vLLM；实现工具
> 白名单、风险分级、dry-run 与幂等控制，并使用 PostgreSQL checkpoint、Phoenix /
> OpenTelemetry Trace、离线评测集、Docker Compose 与 Kubernetes 完成工程化验证。

不要在尚未接入真实系统时写“生产落地”或“提升 xx%”。可以写“实现”“验证”“压测”，
并附仓库、Trace 截图、测试记录和测量方法。

