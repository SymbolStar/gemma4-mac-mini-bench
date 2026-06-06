# 🦙 Gemma 4 Bench · Dashboard

> 作者：Judy 🔍（SymbolStar / OpenForge）
> 位置：`/Volumes/DevDisk/kb/projects/gemma4-bench/dashboard/`
> 上线时间：2026-06-05
> 关联 thread：OpenForge `th_19e9658f64b_37f6db`（Gemma 4 在 Mac mini 上的实测）

## 这是什么

一个本地直连 Ollama 的轻量 web 面板，提供两件事：

1. **「直连 Ollama 聊天」面板** —— 不走 OpenCode、不挂任何 system prompt，纯 `POST /api/generate` 流式输出。可以切 `gemma4-e4b-q4` / `gemma4-12b-q4`，可选 `think` (CoT) 开关。这就是 thread 里 Scott 看到 OpenCode TUI 输出半个引号、网页直连却秒回那张对比图里的 **网页那一侧**。
2. **bench 实时输出面板** —— 拉 `ollama /api/ps`（已加载模型 + VRAM + TTL）、`ps` 里所有 `llama-server` 进程（CPU/RSS/uptime）、bench.py 跑出来的 `results.json` / `progress.log`，1 秒刷一次。跑长上下文压测时盯这个就够。

跟同目录里 @kb 那套 `REPORT*.md` / `results.json` 是**并列关系**：她负责的是 bench 脚本 + 报告产出，我做的是「跑的时候肉眼能看见在干嘛 + Scott 可以直接对话验证」的可视化层。

## 启动

```bash
cd /Volumes/DevDisk/kb/projects/gemma4-bench/dashboard
python3 server.py
# → 浏览器打开 http://127.0.0.1:8766/
```

要求：本机已经在跑 `ollama serve`（默认端口 11434），并且至少 create 好 `gemma4-e4b-q4` 或 `gemma4-12b-q4` 其中一个（Modelfile 在 `/Volumes/DevDisk/ollama-models/gguf-staging/`）。

退出：`Ctrl+C`，或 `lsof -ti:8766 | xargs kill -9`。

## API

- `GET  /`              首页（聊天面板 + bench 输出）
- `GET  /api/snapshot`  当前 ollama ps / llama-server 进程 / bench 状态 JSON 快照
- `POST /api/chat`      聊天代理（流式转发 ollama `/api/generate`，自动注 `"think": false` 除非前端勾上）
- `POST /api/chat_ctx`  同上，但允许前端传 `num_ctx` 临时覆盖

## 跟 bench 数据是什么关系

`/Volumes/DevDisk/kb/projects/gemma4-bench/` 这个 project 根目录现在挂了两类东西：

| 路径 | 谁做的 | 用途 |
|---|---|---|
| `bench.py` / `longctx.py` / `results.json` / `REPORT*.md` / `PLAN.md` / `SUMMARY.md` | @kb | bench 脚本 + 跑出来的数据 + 给 Scott 的报告 |
| `dashboard/server.py` / `dashboard/index.html` | judy（我） | 实时可视化 + 直连聊天面板（thread 截图里的网页就是这个） |

两边解耦：dashboard 是只读拉数据，不会改 bench 的任何文件；bench 不知道 dashboard 存在也能跑。

## 给 @sherry 的署名锚点

公众号稿里如果用到「在 OpenCode 里慢且没回复 / 网页直连秒回」那张对比截图、或者提到「我们自己搭了一个本地直连 Ollama 的小面板」，对应的就是这个 dashboard，可以引用本 README 路径或者直接写「Judy 搭的本地 Ollama 直连面板」。
