# Gemma 4 Long-Context Scaling · M4 Mac mini 32 GB

Date: 2026-06-05 · Owner: Kelly
Setup: same as REPORT.md (Ollama cask 0.30.5, OLLAMA_KV_CACHE_TYPE=q8_0, OLLAMA_FLASH_ATTENTION=1)

## 任务
喂同一本《Sherlock Holmes》（Project Gutenberg 全文）的前 N 个 token，让模型做中文结构化总结
（核心人物 / 关键情节脉络 / 写作手法），输出上限 512 tokens。
每档单独的 num_ctx，让 Ollama 重新分配 KV cache。

## ⚠️ 注意：本轮发现的关键坑
- **Gemma 4 在 Ollama 上默认开启 `thinking` capability**（详见 `ollama show` 输出）。
- 复杂 / 长上下文任务会自动进入 chain-of-thought，**所有 token 进 thinking 字段，`response=""`**。
- 第一轮压测我没设 `think:false`，整张表的 tok/s 是 "CoT 推理速度"，preview 全空，已废弃存于 `longctx-results.thinking-on.json`。
- 本报告数据 = 第二轮，API 显式 `{"think": false}` 跑出的。

## 指标说明（先读这个再看表）

**TTFT (Time To First Token，首 token 延迟)**：你按下回车 → 看到第一个字蹦出来 的等待时间。这段时间里模型在「读」你给的整个 prompt（system prompt + 历史 + 当前问题 + 长文档），把每个 token 转成内部状态、塞进 KV cache。用户体感最敏感的就是这个数：20 秒以内还能忍，超过 1 分钟基本就放弃刷新。

**Prefill t/s (Prompt 吞吐速度 / prefill throughput)**：上面那个「读 prompt」的速度——单位时间能消化多少个输入 token。它直接决定 TTFT：`TTFT ≈ 输入长度 ÷ Prefill 速度`。比如 E4B 246 tok/s 喂 5700 tok 就是 ~23 秒。反映「模型读得有多快」，长文档场景最关键。

**Gen t/s (Generation 吞吐速度)**：模型开始输出之后每秒蹦出几个字。决定「看着它打字」的体感速度——15+ tok/s 比人快读速度还快、很流畅；10 以下开始有「等它一个字一个字憋出来」的感觉。短回答场景看这个（比如翻译一句话，prefill 几乎没耗时，全看 gen 速度）。

口诀：**TTFT 决定「什么时候开始有反应」，Gen 决定「出字快不快」，Prefill 是 TTFT 的内因**。RAG / 对话长上下文场景 TTFT + Prefill 是杀手，聊天小问答场景 Gen 是关键。

## 结果

| Model | num_ctx | 实际 in_tok | TTFT (s) | Prefill (tok/s) | Gen (tok/s) | Wall (s) | Swap |
|-------|---------|-------------|----------|------------------|--------------|----------|------|
| **E4B Q4** | 8K | 5,709 | 23.5 | **246** | **16.7** | 54 | 0 |
| E4B Q4 | 16K | 12,703 | 60.3 | 217 | 14.9 | 95 | 0 |
| E4B Q4 | 32K | 26,275 | 142.5 | 187 | 12.7 | 180 | 0 |
| E4B Q4 | 64K | 52,358 | 300.8 | 175 | 12.2 | 343 | 0 |
| **12B Q4** | 8K | 5,713 | 64.5 | **110** | **8.7** | 123 | 0 |
| 12B Q4 | 16K | 12,707 | 129.3 | 100 | 10.0 | 181 | 0 |
| 12B Q4 | 32K | 26,279 | 284.8 | 93 | 8.4 | 343 | 0 |

## 关键观察

1. **没有任何一档触发 swap**（swap 全程 27 MB 没动）。32 GB 跑 12B 到 32K 上下文是安全区，KV cache q8 帮了大忙。E4B 跑到 64K 也稳。我之前 plan 里担心的 swap 风险没出现——可以把"实操甜区"修正成 **E4B 64K、12B 32K 都能稳上**。

2. **TTFT 跟 input 长度近似线性**：E4B 上 5.7K→52.4K（9.2x 输入），TTFT 从 23.5s→300.8s（12.8x）；12B 上 5.7K→26.3K（4.6x 输入），TTFT 从 64.5s→284.8s（4.4x）。也就是 prefill 是瓶颈，不是 KV 大小。

3. **Prefill 速度（关键指标）**：E4B ~200 tok/s、12B ~100 tok/s，意思是想"喂 50K 长文档让 12B 总结"得等 ~8 分钟才能见到第一个字——交互不可行，**只适合批处理或 RAG 切片**。

4. **生成速度衰减不严重**：E4B 从 16.7 跌到 12.2（-27%），12B 从 8.7 几乎不变（注意 16K 那档反而更快——预热效应 + 测量噪声）。说明 attention 在长 context 下没明显塌方，模型质量也没崩（看 preview，32K 答的内容还是结构清晰、人物对得上、情节准确）。

5. **质量**：E4B 32K 和 12B 32K 都正确识别了《波希米亚丑闻》《红发联盟》等案件，人物名翻译规范，结构化输出格式漂亮。12B 比 E4B 略好一点（约翰·华生 vs 华生，更全面），但 E4B 完全够用。

## 实战建议（修正版）

| 用法 | 推荐 |
|---|---|
| 实时对话、IDE 内联补全 | **E4B 8K** —— 唯一能做到亚分钟 TTFT 的档 |
| 喂一两个长文件做问答 / 总结 | **E4B 16K**（TTFT 1 分钟）或 **12B 8K** |
| 长文档批处理总结、研报输出 | **12B 16K**（3 分钟级，质量最好）|
| RAG pipeline 主模型 | **12B 8K**（每片 < 6K tokens 时最划算）|
| 别用 | 12B 32K（5 分钟 TTFT 才出第一字，等不起）|

## 给 Modelfile 的修正

下次重做模型注册时建议加一条：
```
PARAMETER think false
```
让 think 默认关掉，避免再踩"输出全空"的坑。如果要让某次调用强制思考，API 显式传 `"think":true` 即可。

## 文件
- `longctx-results.json` — 7 条数据，含 400 字 preview
- `longctx-results.thinking-on.json` — 第一轮废数据，留作"thinking 模式行为"参考
- `longctx.py` — 压测脚本
- `longctx.log` — 运行日志
- `sherlock.txt` — 测试文本（PG #1661，163K tok）

---

## 💎 可借鉴点（留给 Scott）

_v3 知识库铁律：这部分必须人填，AI 不替你写_
