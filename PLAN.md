# Gemma 4 on M4 Mac mini · Benchmark Plan

Created: 2026-06-05  Owner: Kelly (kb)  Status: ⏳ downloads in flight

## 目标
在 Scott 的 Mac mini M4 / 32 GB 上本地跑 Gemma 4 12B 和 E4B 两个版本，
拿到 token/s、首 token 延迟、内存峰值、磁盘占用四个硬数据，
最终沉淀一份 `oss-radar/notes/proj-2026-06-gemma4.md`。

## 关键决策
- **运行时**: Ollama（最省事，CLI + HTTP API 一把梭）
- **模型存储位置**: `/Volumes/DevDisk/ollama-models/`（根盘只剩 78 GB，必须挪走）
- **量化档**: Q4_K_M（社区最常用平衡档；12B ≈ 7 GB，E4B ≈ 3 GB）
- **GGUF 来源**: `unsloth/gemma-4-12b-it-GGUF` 和 `unsloth/gemma-4-E4B-it-GGUF`（unsloth 量化做工口碑最好，且带 mmproj 多模态文件）

## 执行步骤

### Phase 0 · 准备（不占 CPU，可现在做）
- [x] 在 DevDisk 建好 `ollama-models/gguf-staging/`
- [ ] 后台下载 4 个文件到 staging：
  - `gemma-4-12b-it-Q4_K_M.gguf` (~7 GB)
  - `gemma-4-12b-it-mmproj-F16.gguf` (~1 GB，多模态可选)
  - `gemma-4-E4B-it-Q4_K_M.gguf` (~3 GB)
  - `gemma-4-E4B-it-mmproj-F16.gguf` (~600 MB)
- 总下载量 ~12 GB，纯网络/磁盘 IO，对 Scott 当前重 task 影响可忽略

### Phase 1 · 安装 Ollama（等 Scott 重 task 跑完再做）
- `brew install ollama` 或下载官方 .app
- 设置 `OLLAMA_MODELS=/Volumes/DevDisk/ollama-models` 写入 `~/.zshrc` 和 launchd plist
- `ollama serve` 后台启动

### Phase 2 · 把 GGUF 注册成 Ollama 模型
- 为每个 GGUF 写 `Modelfile`（含 `FROM`、`PARAMETER num_ctx 8192`、Gemma 4 chat template）
- `ollama create gemma4-12b-q4 -f Modelfile.12b`
- `ollama create gemma4-e4b-q4 -f Modelfile.e4b`

### Phase 3 · Benchmark（统一脚本）
三个固定 prompt，每个跑 3 次取中位数：
1. **翻译**: "把下面这段技术英文翻译成中文：……"（300 词输入，500 token 输出）
2. **Swift 代码**: "用 SwiftUI 写一个三屏 onboarding，带页面指示器"（约 600 token 输出）
3. **数据分析**: 给一段 CSV 让它生成 Python pandas 脚本

记录指标：
| 模型 | prompt | 首 token 延迟 (ms) | tok/s | RSS 峰值 (GB) | 输出质量主观分 |
|------|--------|---------------------|-------|----------------|-----------------|
| 12B Q4 | 翻译 |  |  |  |  |
| 12B Q4 | Swift |  |  |  |  |
| 12B Q4 | CSV |  |  |  |  |
| E4B Q4 | 翻译 |  |  |  |  |
| E4B Q4 | Swift |  |  |  |  |
| E4B Q4 | CSV |  |  |  |  |

工具：Ollama `/api/generate` JSON 流自带 `eval_count/eval_duration`，无需另写计时；内存用 `ps -o rss= -p $(pgrep ollama)` 采样。

### Phase 4 · 产出
- `oss-radar/notes/proj-2026-06-gemma4.md`（事实部分由我填，「💎 可借鉴点」留空给 Scott）
- 一段中文小结回 thread

## 风险 / 注意
- Ollama 改默认目录是常见操作，但首次启动如果环境变量没读到会复制到 `~/.ollama` 浪费 78 GB 余量 → 装完先 `ollama list` 验证路径
- E4B 实际是 4B "effective" 但用 MoE 架构，激活参数小，速度可能比真 4B 还快
- 12B 在 32 GB 上吃 ~10 GB unified memory，应该不会触发 swap，但跑的同时如果开 Xcode 编译会撞车

## 当前进度
- ✅ 评估硬件：M4 / 32 GB / 10 核 GPU，跑 12B 没问题
- ⏳ 下载 GGUF（后台进行中，见 staging 目录 size）
- ⏸️ 等 Scott 重 task 结束 → 装 Ollama
