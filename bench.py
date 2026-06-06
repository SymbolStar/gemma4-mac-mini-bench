#!/usr/bin/env python3
from pathlib import Path
"""Gemma 4 benchmark: 3 prompts × 2 models, capture tok/s + memory peak."""
import json, subprocess, time, urllib.request, urllib.error, os

PROMPTS = {
    "translate": "把下面这段技术英文翻译成自然流畅的中文：\n\nThe transformer architecture has fundamentally changed natural language processing by introducing the self-attention mechanism, which allows the model to weigh the importance of different parts of the input sequence when producing each output token. Unlike recurrent networks, transformers process all positions in parallel, making them much more efficient on modern accelerators and enabling training on vastly larger datasets.",
    "swift_code": "用 SwiftUI 写一个三屏 onboarding 流程：每屏一张全屏图、标题、副标题，底部有页面指示器（PageControl 风格）和「下一步」按钮，最后一屏按钮变「开始体验」。要求代码可直接编译运行，包含 PreviewProvider。",
    "data_analysis": "Given this CSV (one row per sale): order_id,date,product,qty,unit_price,country\n1001,2026-01-15,Widget,3,9.99,US\n1002,2026-01-15,Gadget,1,49.99,UK\n1003,2026-01-16,Widget,2,9.99,FR\n\nWrite a Python pandas script that: 1) loads the CSV, 2) computes total revenue per country, 3) finds the top-selling product by quantity, 4) plots monthly revenue as a line chart. Include all imports.",
}

MODELS = ["gemma4-e4b-q4", "gemma4-12b-q4"]
HOST = "http://127.0.0.1:11434"

def get_ollama_rss_gb():
    try:
        out = subprocess.check_output(["ps", "-axo", "rss,command"], text=True)
        total = 0
        for line in out.splitlines():
            if "ollama" in line.lower() or "llama-server" in line.lower():
                parts = line.strip().split(None, 1)
                if parts and parts[0].isdigit():
                    total += int(parts[0])
        return total / 1024 / 1024  # KB -> GB
    except Exception:
        return -1

def call(model, prompt):
    data = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode()
    req = urllib.request.Request(f"{HOST}/api/generate", data=data, headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=600) as r:
        body = json.loads(r.read())
    wall = time.time() - t0
    return {
        "wall_s": wall,
        "eval_count": body.get("eval_count", 0),
        "eval_duration_ns": body.get("eval_duration", 0),
        "prompt_eval_count": body.get("prompt_eval_count", 0),
        "prompt_eval_duration_ns": body.get("prompt_eval_duration", 0),
        "load_duration_ns": body.get("load_duration", 0),
        "response_preview": (body.get("response", "") or "")[:200],
        "response_full_len": len(body.get("response", "") or ""),
    }

results = []
for model in MODELS:
    # warmup load
    print(f"\n=== warmup {model} ===")
    call(model, "Say OK.")
    time.sleep(2)
    rss = get_ollama_rss_gb()
    print(f"  loaded RSS={rss:.2f} GB")
    for pname, prompt in PROMPTS.items():
        print(f"--- {model} / {pname} ---")
        r = call(model, prompt)
        gen_tok_s = r["eval_count"] * 1e9 / max(r["eval_duration_ns"], 1)
        ttft_ms = (r["prompt_eval_duration_ns"] + r["load_duration_ns"]) / 1e6
        peak_rss = get_ollama_rss_gb()
        r.update({"model": model, "prompt": pname, "gen_tok_s": gen_tok_s, "ttft_ms": ttft_ms, "peak_rss_gb": peak_rss})
        results.append(r)
        print(f"  gen={gen_tok_s:.2f} tok/s  ttft={ttft_ms:.0f} ms  out_chars={r['response_full_len']}  rss={peak_rss:.2f} GB")

with open(str(Path(__file__).parent / "data" / "results.json"), "w") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)
print("\nDONE. Results written.")
