EmoMate｜队长先看这一页
整理日期：2026-09-28
仓库：smile721/EmoMate（Private）

这份材料分成两条路线：

01_无RAG_参赛推理程序
  来源是你桌面原有的轻量参赛推理包，内有 run_inference.py、start.sh、配置、Schema、测试样例和平台说明。
  这是模型推理入口，不带 RAG 记忆检索。默认把 memory_refs 设为空数组。

02_有RAG_SQLite关键词检索
  对应 GitHub 私有仓库的 RAG_dly 分支，目录 rag_memory_delivery_v0_1。
  当前实现是 SQLite 持久化 + 关键词召回；不是已经接好向量数据库/Embedding 的完整语义 RAG。
  这里放了测试样例、取源码脚本和运行命令。队长要有 smile721/EmoMate 的读取权限，才能把真实源码克隆下来。

重要：两条路线当前都没有模型权重，也没有真实的正式模型成绩。无RAG要拿到算法同学提供的权重或可用推理服务后才会产出真实模型回复。RAG 路线可先跑分支自带的官方格式 Demo，但它是记忆模块基线/联调程序，不可当成正式模型成绩。

GitHub 上已有的数据与隐私处理
- 不包含完整训练集、验证集、账号密码或 API Key。
- 当前 RAG 源码仍保存在私有仓库 RAG_dly 分支；私有代码需要仓库权限。
- RAG 分支在此页面可查看：https://github.com/smile721/EmoMate/tree/RAG_dly
- 当前页面显示该分支比 main 多 2 个提交，最新提交 b2a69bc（优先根据 target_user_turn_id 找目标用户消息）。

平台运行前让队长确认
1. 咪咕 Linux 实例可以激活 conda_env，Python、GPU、CUDA、PyTorch 版本可用。
2. 无RAG模型权重/推理服务已准备，并填好 inference_config.json。
3. 队长账号能读取私有仓库 smile721/EmoMate。
4. RAG 的测试只用轻量样例；完整验证集由评测同学单独提供，不放进本包。
5. 样例 ID 与 Schema 正则看起来存在差异；正式提交前由评测/平台负责人确认 ID 规则，不能擅自改 ID。

具体命令在各自文件夹的 README 中。发给队长时，发本文件夹或同目录的两个单独 ZIP 包均可。
