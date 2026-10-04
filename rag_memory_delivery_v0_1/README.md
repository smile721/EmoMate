# RAG Memory Delivery v0.2 Official Baseline

这是基于官方“数字人综合情感陪伴对话模型”数据格式改造后的 RAG 记忆模块基线。
交付包只保留记忆抽取、召回、SQLite、官方格式适配和评测接口。

当前版本的定位是：先保证比赛格式、数据流和可复现评测正确，再逐步替换为更强的
Embedding、向量检索和 Multi-Agent 实现。

## 内容

- `src/memory/`：本周继续优化后的记忆模块，包含 history 标准化、有来源召回和画像证据。
- `src/official_adapter.py`：官方字段适配，输出 `response_text`、`emotion_label`、`user_profile`、`memory_refs`。
- `src/storage.py`：SQLite 持久化记忆和 user_id 隔离。
- `run_official_demo.py`：读取官方 `test_inference_data.jsonl` 并生成 `submission.jsonl` 和 `performance_report.json`。
- `data/official_input_sample.jsonl`：与赛方字段一致的最小联调输入。
- `docs/memory_interface_v1.md`：本周正式记忆接口文档，包含参数、返回值和示例。
- `evaluate_official.py`：读取官方 `val_public.jsonl`，评估格式、情绪、画像和记忆引用基线。
- `submission_check.py`：离线结构、官方字段和 SQLite 自检。

文件名带“（忽略）”的是旧版说明、兼容层或非官方联调草稿，不纳入本周提交；`.gitignore` 已排除这些文件。

## 运行

```bash
cd rag_memory_delivery_v0_1
python3 submission_check.py
python3 run_official_demo.py data/official_input_sample.jsonl ./official_result
```

## 使用官方样例

不要把官方 69 MB 训练集直接提交进仓库。将官方压缩包解压到本地后运行：

```bash
python3 run_official_demo.py \
  /path/to/数字人综合情感陪伴对话模型/test_inference_data.jsonl \
  ./official_result
```

验证集评测：

```bash
python3 evaluate_official.py \
  /path/to/数字人综合情感陪伴对话模型/训练-验证-数据集/val/val_public.jsonl \
  --limit 100
```

官方推理输出必须包含：

```json
{
  "id": "test_000001_t5",
  "response_text": "...",
  "emotion_label": "anxiety",
  "user_profile": {"personality_traits": [], "interests": [], "style": []},
  "memory_refs": ["mem_000123"]
}
```

## 与推理岗的职责边界

本目录不提供正式 `start.sh` 或 Dockerfile。RAG 岗负责维护 `src/memory/`、官方适配函数和接口文档；自动化工程脚本岗负责依据赛方原始规范实现正式 `start.sh TEST_FILE RESULT_DIR`、批量推理流程和最终 Docker 镜像。

正式镜像构建前，推理岗应确认 Python 版本、模型权重路径、离线依赖、入口执行权限和最终输出目录。RAG 岗配合检查生成的 `submission.jsonl` 是否满足官方 Schema。

## 团队本周交付和后续扩展

本周交付的是此前的基础 demo，现在已补充官方格式适配：

1. `run_official_demo.py`：演示官方输入到官方提交输出的完整链路；
2. `submission_check.py`：检查官方 Schema 字段、核心检索和 SQLite 接口；
3. `evaluate_official.py`：在官方验证集上做结构和标签基线评测；
4. `docs/memory_interface_v1.md`：提供 Prompt 岗和推理岗需要的参数、返回值、来源证据和调用示例。

后续第一批交付为 SQLite + 评测 + 真实数据接口 + 完整 demo；第二批为 Multi-Agent
架构、协议、记忆治理和可运行骨架；第三批为接入 EmoMate 真实对话流程。

主要实现代码已经迁移到 `src/memory/`：

- `core.py`：标准化官方 history、抽取带来源记忆并完成基础召回；
- `profile.py`：生成 user_profile，并为每个标签提供原始轮次证据；
- `interface.py`：统一返回 context、memory_refs、来源、画像证据和耗时；
- `docs/memory_interface_v1.md`：团队接入所需的参数、返回值和示例。

模块只使用 Python 标准库，不会覆盖或修改 EmoMate 现有文件。官方训练集和验证集保留在参赛资料压缩包中，通过命令行路径传入。
