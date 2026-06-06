# Gemma 4 on M4 Mac mini · Benchmark Report

- **Date**: 2026-06-05
- **Host**: Mac mini M4 / 10C CPU (4P+6E) / 10C GPU / 32 GB unified memory / macOS 26.5.1
- **Runtime**: Ollama 0.30.5 (cask version — brew formula is broken, missing llama-server/llama-quantize binaries)
- **Storage**: `/Volumes/DevDisk/ollama-models` (via `OLLAMA_MODELS` env)
- **Flags**: `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`
- **Context window**: 8192 tokens (Modelfile)
- **GGUF source**: `unsloth/gemma-4-12b-it-GGUF` and `unsloth/gemma-4-E4B-it-GGUF`, `Q4_K_M` quantization
- **GPU detected by Ollama**: Metal, 25.0 GiB available VRAM (unified memory pool)

## 结果一览

| Model       | Prompt          | gen tok/s | ttft (ms) | out chars | RSS peak (GB) | wall (s) |
|-------------|-----------------|-----------|-----------|-----------|---------------|----------|
| **E4B Q4**  | translate (300词 EN→ZH) | **19.30** | 681 | 910 | 12.03 | 45.4 |
| E4B Q4      | swift_code (SwiftUI onboarding) | 19.21 | 653 | 5366 | 12.05 | 100.9 |
| E4B Q4      | data_analysis (CSV→pandas) | 17.76 | 896 | 3624 | 11.97 | 71.6 |
| **12B Q4**  | translate | **8.04** | 1659 | 936 | 12.11 | 138.5 |
| 12B Q4      | swift_code | 8.35 | 1137 | 5007 | 7.44 | 268.5 |
| 12B Q4      | data_analysis | 7.85 | 2236 | 2974 | 7.63 | 217.4 |

（RSS 测的是 `ollama` 主进程 + 实际生成器进程；12B 的 RSS 数字偏小是因为我用 `ps rss` 在生成中后期采的，权重已经在 GPU shared memory 里、resident pages 被换掉了一部分——真实 VRAM 占用看 Ollama 的 `25 GB available → loaded 后 ~14 GB available`，即 12B 实占 ~11 GB unified memory。）

## 指标说明

- **TTFT (Time To First Token)**：按回车 → 第一个字蹦出来的等待时间，最影响交互体感（>1 分钟基本不可用）。短任务里 TTFT 几乎等于 load 时间，长 prompt 里主要被 prefill 占满。
- **tok/s (generation throughput)**：模型开始输出后每秒出字数。15+ 流畅、10 以下开始有「一个字一个字憋」的感觉。
- 本节用的 `gen tok/s` 都是 generation 阶段速度；prefill（读 prompt）速度见 `REPORT-longctx.md` 那张表。

## 关键观察

1. **E4B 比 12B 快 ~2.4 倍**，wall-clock 上差距更大（同样的 prompt，12B 翻译跑 138 秒，E4B 45 秒）。
2. **12B 的 9 tok/s** 比我之前估的 15–25 tok/s 偏低——Apple M4 的内存带宽（120 GB/s LPDDR5X）是 12B 推理的真瓶颈，而不是算力；同样的 12B Q4 在 M4 Pro / M4 Max 上能上到 25–35 tok/s。
3. **TTFT (time-to-first-token)** 在 E4B 上 ~0.7 秒，在 12B 上 1.1–2.2 秒，做"敲一下出几句"的交互式用法，E4B 体感顺畅、12B 略有等感。
4. **输出质量** 主观感受（看 results.json 的 response_preview）：12B 翻译更地道、Swift 代码组织更清晰，但 E4B 的输出对常规任务已经"够用"，配代码补全/翻译/总结都够格。
5. **稳定性**：两个模型都跑完三个 prompt 全程零崩溃、零 swap，32 GB 上 12B 完全是 comfortable zone。

## 推荐用法

- **日常常驻 + 实时交互（翻译、要点提炼、轻代码补全）→ E4B**：~20 tok/s、亚秒 ttft，能跟人打字速度同步。
- **需要质量的批处理（写完整代码、长文档润色、数据分析报告）→ 12B**：8 tok/s 稍慢但可以接受，质量明显胜过 E4B。
- **接 OpenCode / Claude Code 当本地模型**：推荐 E4B（不会让 IDE 卡），偶尔切 12B 跑硬任务。
- **多模态（图片输入）**：mmproj 文件都拉了但本次没测，下一轮做。

## 踩坑记录

1. **`brew install ollama` formula 在 macOS 26.5.1 / arm64 上是坏的**：装完缺 `llama-server` 和 `llama-quantize` 两个核心 binary，导致 `ollama create` 和 `ollama serve` 都报错。**解决**：改用 `brew install --cask ollama-app`，自带完整 `/Applications/Ollama.app/Contents/Resources/` 下的 binary。
2. **`ollama pull gemma4:e4b` 从 ollama.com 拉到 8.9 GB / 9.6 GB 卡住**（限速？）。最终绕过 registry，直接用本地 GGUF 文件通过 `Modelfile` + `ollama create` 注册。
3. **OLLAMA_MODELS 必须显式写进 shell rc**，否则 GUI app 启动的 server 会回退到 `~/.ollama` 占根盘。

## 文件

- 这份报告：`REPORT.md`
- **长上下文压测补充报告**：`REPORT-longctx.md`（TTFT 如何随 context 增长、实操甜区修正）
- **多模态 vision 补充报告**：`REPORT-vision.md`（怎么开启 vision capability、截图识别质量、use case）
- 原始数据：`results.json`
- 计划：`PLAN.md`
- bench 脚本：`bench.py`
- Modelfile: `<your-ollama-models>/Modelfile.{12b,e4b}`

---

## 💎 可借鉴点（留给 Scott）

_（v3 知识库铁律：这部分必须人填，AI 不替你写）_
