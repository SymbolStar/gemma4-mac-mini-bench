# Gemma 4 on Mac mini M4 / 32GB · 总测试报告

- **完成日期**: 2026-06-06
- **机器**: Mac mini M4（Mac16,10）/ M4 SoC / 10 核 CPU（4P+6E）/ 10 核 GPU / 32 GB 统一内存 / macOS 26.5.1
- **运行时**: Ollama 0.30.5（cask 版，brew formula 在 macOS 26 / arm64 上是坏的）
- **模型存储**: `/Volumes/DevDisk/ollama-models/`（`OLLAMA_MODELS` 环境变量重定向）
- **关键参数**: `OLLAMA_FLASH_ATTENTION=1`、`OLLAMA_KV_CACHE_TYPE=q8_0`、Metal GPU 加速
- **测试覆盖**: 短文本任务 + 长上下文压测 + 多模态（E4B + 12B 各做一遍）+ OpenCode 集成

---

## 一、TL;DR — 给"我就想看结论"的人

**Gemma 4 在 Mac mini M4 / 32GB 上完全可用，但要分清楚 E4B 和 12B 的分工，且别把它当云端 Claude / GPT 那样无脑接 IDE。**

| 维度 | E4B Q4_K_M | 12B Q4_K_M |
|---|---|---|
| 模型大小 | 5.0 GB | 7.1 GB |
| 短任务 gen 速度 | **19 tok/s** | 8 tok/s |
| 短任务 TTFT | < 1s | 1-2s |
| 长 ctx（32K 输入）| 142s 首字 / 12.7 tok/s | 285s 首字 / 8.4 tok/s |
| 长 ctx 极限 | **64K 安全** | 32K 安全 |
| Vision 速度（截图）| **20s** | 43s |
| Vision 速度（照片）| **17s** | 60s |
| 角色定位 | **实时对话伙伴** | **批处理重活外包** |

**关键判断**：M4 base 内存带宽 120 GB/s 是真正的瓶颈，**12B 的 8 tok/s 不是算力不够、是带宽喂不饱**——Pro/Max 上同模型能跑到 25-35 tok/s。

---

## 二、原始 PLAN 完成度

最早 [[kb/PLAN.md]] 立的目标是：拿到 token/s + ttft + 内存峰值 + 磁盘占用 4 个硬数据。**全部完成**，且超出原计划：

| Phase | 原计划 | 实际完成 |
|---|---|---|
| Phase 0 准备 | 下载 4 个 GGUF（~12 GB）到 DevDisk | ✅ 19 分钟下完，峰速 25 MB/s |
| Phase 1 安装 | 装 Ollama + 改默认目录 | ✅ 踩了 brew formula 坑，切 cask 版搞定 |
| Phase 2 注册 | 写 Modelfile + `ollama create` | ✅ 4 个模型注册（e4b/12b 文本版 + e4b/12b vision 版）|
| Phase 3 Benchmark | 3 prompt × 2 模型 短任务 | ✅ 见第三节 |
| Phase 4 产出 | REPORT + 留「💎 可借鉴点」位 | ✅ 三份 REPORT 落盘 |
| **追加** Phase 5 | 长上下文压测 | ✅ E4B 4 档、12B 3 档 |
| **追加** Phase 6 | OpenCode 集成 | ⚠️ 集成成功但 Build mode 撞 system prompt |
| **追加** Phase 7 | 多模态 vision | ✅ E4B+12B 都跑通 |

---

## 三、短文本任务实测（来自 [[kb/REPORT.md]]）

3 个固定 prompt × 2 个模型，每条都让模型出 ~500 token 的回答：

| 模型 | 翻译 (300词 EN→ZH) | Swift onboarding 代码 | CSV→pandas 分析 |
|---|---|---|---|
| **E4B Q4** | 19.3 tok/s · ttft 0.7s | 19.2 tok/s · ttft 0.65s | 17.8 tok/s · ttft 0.9s |
| **12B Q4** | 8.0 tok/s · ttft 1.7s | 8.4 tok/s · ttft 1.1s | 7.9 tok/s · ttft 2.2s |

**E4B 体感**：跟人快读速度同步、亚秒首字，可以当对话伙伴。
**12B 体感**：单次出长答 1-4 分钟，发出去就走，质量明显更高。
**内存**：两个都全程零 swap，32 GB 是 comfortable zone。

---

## 四、长上下文实测（来自 [[kb/REPORT-longctx.md]]）

喂《Sherlock Holmes》前 N 个 token 让模型做中文结构化总结，每档 num_ctx 单独跑：

| Model | num_ctx | 实际 in_tok | TTFT | Prefill t/s | Gen t/s | Swap |
|---|---|---|---|---|---|---|
| **E4B Q4** | 8K | 5,709 | 23.5s | 246 | **16.7** | 0 |
| E4B Q4 | 16K | 12,703 | 60.3s | 217 | 14.9 | 0 |
| E4B Q4 | 32K | 26,275 | 142.5s | 187 | 12.7 | 0 |
| E4B Q4 | 64K | 52,358 | **300.8s** | 175 | 12.2 | 0 |
| **12B Q4** | 8K | 5,713 | 64.5s | 110 | **8.7** | 0 |
| 12B Q4 | 16K | 12,707 | 129.3s | 100 | 10.0 | 0 |
| 12B Q4 | 32K | 26,279 | **284.8s** | 93 | 8.4 | 0 |

**关键观察**：
1. **没有任何一档触发 swap**（q8 KV cache 起决定性作用）。
2. **TTFT 与 input 长度近似线性**——这是 prefill 在主导。
3. **Generation 速度衰减不严重**——E4B 从 16.7 跌到 12.2（-27%），12B 几乎不变。
4. **质量没崩**——E4B 32K 和 12B 32K 都能正确识别《波希米亚丑闻》《红发联盟》等案件，结构化输出干净。

**修正后的实操甜区**：E4B 安全到 64K、12B 安全到 32K（之前 plan 里担心 12B@32K 冲爆 32GB 是过虑）。

**指标速查**：
- **TTFT**（首字延迟）= 用户体感最敏感的数字，决定"什么时候开始有反应"
- **Prefill t/s** = 模型读 prompt 的速度，是 TTFT 的内因
- **Gen t/s** = 模型出字速度，决定"看着它打字"的流畅度

---

## 五、多模态 Vision 实测（来自 [[kb/REPORT-vision.md]]）

**关键坑**：原 `gemma4-e4b-q4` / `gemma4-12b-q4` 不带 vision，必须另起 Modelfile 用 `ADAPTER` 指向 mmproj 文件：

```
FROM .../gemma-4-E4B-it-Q4_K_M.gguf
ADAPTER .../gemma-4-E4B-it-mmproj-F16.gguf
PARAMETER num_ctx 8192
```

create 之后 `ollama show` 里就有 `vision` 和 `audio` capability 了。

**实测数据**：

|  | E4B vision | 12B vision | 12B/E4B |
|---|---|---|---|
| 山谷照片 (550×368) | 17.5s | 60.3s | 3.4× |
| OpenCode TUI 截图 (189 KB) | 20.6s | 43.6s | 2.1× |

**质量对比**：
- **12B 提升集中在细节**：摄影语汇（宝石蓝、对角线深度）、UI 数字（响应耗时 36.2s/30.7s 这种 E4B 漏掉的）、软件型号猜测（猜到 Warp 类终端）
- **E4B 够用场景**：快速截图问答、上下文足够就行

**适合场景表**：

| 场景 | E4B | 12B |
|---|---|---|
| 截图问答（"这报错怎么解决"）| ✅✅✅ | ✅✅✅ |
| 本地 OCR + 理解 | ✅✅ | ✅✅✅ |
| 技术架构图/电路图阅读 | ⚠️ | ✅✅✅ |
| 隐私敏感界面 | ✅✅✅ | ✅✅✅ |
| 实时视频流 | ❌ | ❌ |

---

## 六、OpenCode 集成（详见 thread）

- ✅ Provider 配置完成：`~/.config/opencode/opencode.json` 加 `ollama-local` openai-compatible provider
- ✅ CLI 模式可用：`opencode run -m ollama-local/gemma4-e4b-q4 "say hi"` 正常出答案
- ❌ TUI Build mode **不能用本地小模型**：Build 注入上千 token 的 system prompt + 工具规范，E4B 直接沉默（只蹦出半个引号 `"`），12B 也撑得很难看
- ✅ 解决路径：切 Chat / Plan 模式（system prompt 大幅缩短）或者干脆用网页直连 ollama

**结论**：本地小模型在 OpenCode 里只适合 chat 模式当对话伙伴，**不适合当编码 agent**。真正的编码 agent 任务继续用 Claude Sonnet / GPT-5。

---

## 七、踩坑清单（按重要度）

1. **`brew install ollama` formula 在 macOS 26 / arm64 上是坏的**——缺 `llama-server` / `llama-quantize` 两个核心 binary，导致 `ollama create` 和 `ollama serve` 都报错。**必须用 `brew install --cask ollama-app`**。

2. **Gemma 4 默认开启 thinking 模式**——复杂任务（特别是长 prompt 总结）会自动进 CoT，所有 token 进 `thinking` 字段，用户看到 `response=""`。**API 调用时必须显式传 `"think":false`**，或者在 Modelfile 里 `PARAMETER think false`。

3. **OpenCode `limit.context` 和 ollama `num_ctx` 必须对齐**——OpenCode 端是上限不是预算（实际请求按你 prompt 长度走），ollama 端是硬截断。两边数字不一致会出现"OpenCode 切 64K 进去 ollama 当 8K 截"的失配。

4. **mmproj 文件要单独 ADAPTER 进 Modelfile**——`gemma4-e4b-q4` 不带 vision，必须 create 一个新模型 `gemma4-e4b-vision`。

5. **M4 base 的瓶颈是带宽不是算力**——估算 12B 速度时不能照搬 M2 Pro / M4 Pro 的数字，要乘 0.5-0.7 折扣。

---

## 八、实战场景推荐（一图流）

| 任务 | 推荐 | 理由 |
|---|---|---|
| IDE 行内补全 / 实时对话 | E4B 8K | 唯一亚分钟 TTFT |
| 翻译一段、解释一个概念 | E4B 8K | 19 tok/s 流畅 |
| 单文档问答 / 总结 | E4B 16K 或 12B 8K | 1 分钟级 |
| 批处理长文档 | **12B 16K** | 3 分钟级，质量最好 |
| 写完整模块代码 | github-copilot/claude-sonnet | 本地不靠谱 |
| 截图问答 | **E4B vision** | 20 秒一张 |
| 架构图 / 复杂 dashboard 阅读 | **12B vision** | 细节准确度值这 2× 时间 |
| 处理公司敏感代码 / 内部截图 | 本地（任意档）| 隐私场景的杀手锏 |
| 断网时 | 本地（任意档）| 离线场景的杀手锏 |

---

## 九、文件清单

```

├── PLAN.md                     # 原计划
├── REPORT.md                   # 短任务主报告
├── REPORT-longctx.md           # 长上下文压测
├── REPORT-vision.md            # 多模态测试
├── SUMMARY.md                  # 本文件
├── bench.py                    # 短任务 bench 脚本
├── longctx.py                  # 长上下文压测脚本
├── results.json                # 短任务原始 6 条
├── longctx-results.json        # 长上下文原始 7 条
├── longctx-results.thinking-on.json  # 第一轮废数据（thinking 没关）
├── vision-12b-results.json     # 12B vision 原始 2 条
├── sherlock.txt                # 长文档测试源（PG #1661）
├── screenshots/                # vision 测试用截图
└── dashboard/                  # ⚠️ judy 的产出：直连 ollama 聊天 + bench 可视化面板
    ├── README.md               # 作者 / 启动 / API 说明（见 [[judy/dashboard-README.md]]）
    ├── server.py               # 端口 8766 / http://127.0.0.1:8766/
    └── index.html
```

Modelfile 在 `<your-ollama-models>/`：`Modelfile.{12b,e4b,12b-vision,e4b-vision}`。

OpenCode config: `~/.config/opencode/opencode.json`。

---

## 💎 可借鉴点（留给 Scott）

_v3 知识库铁律：人写_
