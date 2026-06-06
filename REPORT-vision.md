# Gemma 4 Vision · M4 Mac mini 32GB

- **Date**: 2026-06-06
- **Host**: Mac mini M4 / 32 GB / macOS 26.5.1
- **Runtime**: Ollama 0.30.5 (cask) + Metal
- **Model**: `gemma4-e4b-vision` (E4B Q4_K_M + mmproj F16, via `ADAPTER` 指令)

## TL;DR

E4B + mmproj 在 M4 / 32GB 上是"**20 秒级截图理解工具**"——扔图等 20 秒拿到详细描述，识别准确度达到 GPT-4V mini 水平，**不是实时视觉对话**，但完全能用。

## 关键坑：vision 要单独建一个模型

原来 `ollama create` 出来的 `gemma4-e4b-q4` / `gemma4-12b-q4` **不带 vision capability**——`ollama show` 里只有 `completion / tools / thinking`，没有 `vision`。

正确做法是另起一个 Modelfile，用 `ADAPTER` 指向 mmproj 文件：

```
FROM <your-ollama-models>/gemma-4-E4B-it-Q4_K_M.gguf
ADAPTER <your-ollama-models>/gemma-4-E4B-it-mmproj-F16.gguf

PARAMETER num_ctx 8192
PARAMETER temperature 0.4
PARAMETER stop "<end_of_turn>"
PARAMETER stop "<start_of_turn>"
```

`ollama create gemma4-e4b-vision -f Modelfile.e4b-vision` 之后 `ollama show` 里 capability 就有 `vision` 和 `audio` 了（mmproj F16 同时携带这两个 projector）。

## 实测数据

| 图片 | 大小 | 任务 | Wall (s) | 输入 tok | 输出 tok |
|---|---|---|---|---|---|
| GStatic 山谷风光 webp | 550×368, 30 KB | 中文详细描述 | **17.5** | ~280 | 400 |
| OpenCode TUI 截图 PNG | 189 KB | 中文识别 UI/状态栏 | **20.6** | 307 | 497 |

调用方式（关键参数）：
```bash
curl http://127.0.0.1:11434/api/chat -d '{
  "model": "gemma4-e4b-vision",
  "messages": [{"role":"user", "content":"...", "images":["<base64>"]}],
  "stream": false,
  "think": false,
  "options": {"num_predict": 500, "num_ctx": 8192}
}'
```

`think:false` 仍然要显式传，跟纯文本场景同理。

## 质量定性（看 OpenCode TUI 截图测试）

E4B vision 对一张 OpenCode TUI 截图的识别结果：

- ✅ 正确识别 "这是 terminal/CLI 程序，在跑本地 LLM 推理服务 + Ollama"
- ✅ 看清楚状态栏文字：`Gemma 4 E4B (real-time)`、`Ollama (local M4)`、`Build` mode
- ✅ 看到数字：`8.2K (13%)` 状态信息、`ctrl+p commands` 快捷键提示
- ⚠️ 一处误读：中文 prompt 里"翻译成英文"被解读成"模型输出英文"，但不影响主旨
- 整体结构化输出（分 1/2/3 三个小节回答问题），格式干净

## use case 推荐

| 场景 | 适用度 | 备注 |
|---|---|---|
| 截图问答（"这报错怎么解决"） | ✅✅✅ | 杀手级，省去打字描述 UI |
| 本地 OCR + 理解 | ✅✅ | 比纯 OCR 工具强，能"理解"截图含义 |
| 隐私敏感界面（公司架构图、敏感截图） | ✅✅✅ | 本地跑，不上云端 |
| 辅助 debug（让 Gemma 先看截图找问题） | ✅✅ | 实战已经验证（昨晚的 OpenCode Build mode 坑）|
| 实时视频流/连续帧分析 | ❌ | 20 秒/张，根本跟不上 |
| 高精度 OCR（小字、表格） | ⚠️ | 没专门测，估计不如 PaddleOCR 这种专业模型 |

## 12B vision 实测对比

同样两张图，在 `gemma4-12b-vision` （`ADAPTER` 指向 12B mmproj F16 / 116 MB）上重跑：

|  | E4B vision | **12B vision** | 12B/E4B 倍数 |
|---|---|---|---|
| 山谷照片 (550×368) | 17.5s | **60.3s** | 3.4× |
| OpenCode TUI 截图 (189 KB) | 20.6s | **43.6s** | 2.1× |

**质量对比**（完整 response 看 `vision-12b-results.json`）：

- **风景描述**：12B 明显更细致——会用「北欧或高山地貌」「宝石蓝」「对角线与深度」这种摄影语汇；能明确区分前景 / 中景 / 背景三层。E4B 偏「绿色系为主」这种笼统归纳。
- **UI 截图**：12B 读到了 E4B 漏掉的细节——特别是「响应耗时 36.2s / 30.7s」这两个状态栏数字；软件类型猜到「Warp 类 AI 集成终端」。两个都误读了「请翻译」那条指令（这是 prompt 本身歧义）。

**选型判断**：
- 12B vision 适合 “物件细节重要” 场景——技术架构图、摄影作品分析、复杂 dashboard 读数、发票账单 OCR。需要换 ~2.5× 时间。
- E4B vision 适合 “上下文足够就行” 场景——快速的 “这张图是什么” 问答、截图类 debug。
- 实际工作流：默认 E4B、需要质量时动一下“用 12B 重看一遍”。

## 12B vision 没测

mmproj 文件也拉了 12B 版本（116 MB），同样套路 `ollama create gemma4-12b-vision`。**已实测**，详细数据见上一节。

## 文件

- 报告：`REPORT-vision.md`
- 测试图：`screenshots/` (OpenCode TUI 截图)
- E4B Modelfile: `<your-ollama-models>/Modelfile.e4b-vision`
- 12B Modelfile: `<your-ollama-models>/Modelfile.12b-vision`
- 12B 实测原始数据：`vision-12b-results.json`

---

## 💎 可借鉴点（留给 Scott）

_v3 知识库铁律：人写_
