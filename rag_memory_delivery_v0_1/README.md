# RAG Memory Delivery v0.2 Official Baseline

这是基于官方“数字人综合情感陪伴对话模型”数据格式改造后的比赛基线。
它保留原来的记忆检索演示，并新增官方推理输出、SQLite 持久化和验证集评测入口。

当前版本的定位是：先保证比赛格式、数据流和可复现评测正确，再逐步替换为更强的
Embedding、向量检索和 Multi-Agent 实现。

## 内容

- `src/memory_module.py`：基础记忆抽取、关键词召回与上下文构建。
- `src/official_adapter.py`：官方字段适配，输出 `response_text`、`emotion_label`、`user_profile`、`memory_refs`。
- `src/storage.py`：SQLite 持久化记忆和 user_id 隔离。
- `run_official_demo.py`：读取官方 `test_inference_data.jsonl` 并生成 `submission.jsonl` 和 `performance_report.json`。
- `docker_entrypoint.py`：比赛平台容器自动入口，启动后自动读取输入并输出提交文件。
- `Dockerfile`：可用评委基础镜像构建的提交镜像。
- `interface_document.md`：团队接口文档和岗位协作边界。
- `evaluate_official.py`：读取官方 `val_public.jsonl`，评估格式、情绪、画像和记忆引用基线。
- `submission_check.py`：离线结构、官方字段和 SQLite 自检。
- `api.md`：接口说明。
- `interface_document.md`：团队接口文档和岗位协作边界。

## 运行

```bash
cd rag_memory_delivery_v0_1
python3 submission_check.py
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

## Docker 提交运行方式

> 说明：Docker 文件是为后续自动化工程脚本岗联调预留的骨架，不属于当前 RAG 记忆模块开发岗的本周个人验收范围。当前优先验收 Python 入口、官方输出格式、接口文档和召回效果。

比赛要求是“构建项目 → 配置自动运行入口 → 提交 Docker 镜像 → 平台离线测试”。本目录已提供自动入口：容器启动后不需要人工操作，默认读取 `/input/test_inference_data.jsonl`，并写入 `/output/submission.jsonl` 和 `/output/performance_report.json`。

```bash
docker build -t emomate-rag:latest .
docker run --rm \
  -v "$PWD/docker_input:/input:ro" \
  -v "$PWD/docker_output:/output" \
  emomate-rag:latest
```

如果组委会提供了指定基础镜像，使用下面方式构建：

```bash
docker build --build-arg BASE_IMAGE=<组委会基础镜像> -t emomate-rag:latest .
```

平台目录不同于默认值时，可通过 `INPUT_DIR`、`OUTPUT_DIR` 或 `INPUT_FILE` 环境变量覆盖。提交前必须在本地验证容器能够无人工干预完成推理并生成合法 `submission.jsonl`。

## 团队本周交付和后续扩展

本周交付的是此前的基础 demo，现在已补充官方格式适配：

1. `run_official_demo.py`：演示官方输入到官方提交输出的完整链路；
2. `submission_check.py`：检查官方 Schema 字段、核心检索和 SQLite 接口；
3. `evaluate_official.py`：在官方验证集上做结构和标签基线评测；
4. `docker_entrypoint.py`：为自动化工程脚本岗预留的容器入口，不属于当前 RAG 岗位个人验收。

后续第一批交付为 SQLite + 评测 + 真实数据接口 + 完整 demo；第二批为 Multi-Agent
架构、协议、记忆治理和可运行骨架；第三批为接入 EmoMate 真实对话流程。

主要实现代码是 `src/memory_module.py`：

- `load_jsonl` 读取历史对话；
- `extract_memories` 抽取偏好、计划和身份信息；
- `MemoryStore.search` 召回并排序相关记忆；
- `MemoryStore.build_context` 把记忆整理为大模型可使用的上下文。

模块只使用 Python 标准库，不会覆盖或修改 EmoMate 现有文件。官方训练集和验证集保留在参赛资料压缩包中，通过命令行路径传入。
