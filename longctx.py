#!/usr/bin/env python3
from pathlib import Path
"""Long context scaling test for Gemma 4 on M4 Mac mini.

Loads Sherlock Holmes (~108K words ≈ ~140K tokens), truncates to varying lengths
in tokens (using ollama /api/tokenize), runs summarization, captures ttft/tok-s/RSS.
Tests multiple num_ctx values; recreates the ollama model with a new Modelfile
between runs because num_ctx is baked in at load time.
"""
import json, os, subprocess, time, urllib.request

HOST = "http://127.0.0.1:11434"
TEXT = open(str(Path(__file__).parent / "sherlock.txt")).read()

PROMPT_SUFFIX = "\n\n---\n以中文写一份这本书的结构化总结：1) 核心人物 3-5 个，2) 关键情节脉络（按时间序，6-10 条），3) 写作手法的两个最显著特点。每点 1-2 句话，不要展开。"

# rough char->token ratio for english+latin scripts: ~3.5 chars/token for gemma tokenizer
CHARS_PER_TOK = 3.5

def truncate_to_target_tokens(text, target_tok):
    return text[: int(target_tok * CHARS_PER_TOK)]

def call(model, prompt, num_ctx, num_predict=512):
    data = json.dumps({
        "model": model, "prompt": prompt, "stream": False,
        "think": False,
        "options": {"num_ctx": num_ctx, "num_predict": num_predict, "temperature": 0.3}
    }).encode()
    req = urllib.request.Request(f"{HOST}/api/generate", data=data, headers={"Content-Type":"application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=1800) as r:
        body = json.loads(r.read())
    wall = time.time() - t0
    return {
        "wall_s": wall,
        "load_ms": body.get("load_duration", 0)/1e6,
        "prompt_eval_count": body.get("prompt_eval_count", 0),
        "prompt_eval_ms": body.get("prompt_eval_duration", 0)/1e6,
        "eval_count": body.get("eval_count", 0),
        "eval_ms": body.get("eval_duration", 0)/1e6,
        "response_preview": (body.get("response","") or "")[:400],
    }

def mem_pressure_pct():
    """Returns memory pressure (% non-free pages) via vm_stat."""
    try:
        out = subprocess.check_output(["vm_stat"], text=True)
        pages = {}
        for line in out.splitlines():
            if ":" in line and "Pages" in line:
                k, v = line.split(":", 1)
                v = v.strip().rstrip(".")
                if v.isdigit():
                    pages[k.strip()] = int(v)
        free = pages.get("Pages free", 0) + pages.get("Pages speculative", 0)
        total = sum(pages.values())
        return round(100 * (1 - free/total), 1) if total else -1
    except Exception:
        return -1

def swap_used_mb():
    try:
        out = subprocess.check_output(["sysctl", "-n", "vm.swapusage"], text=True).strip()
        # vm.swapusage: total = 4096.00M  used = 1234.50M  free = ...
        for tok in out.split():
            if tok.startswith("used"):
                pass
        import re
        m = re.search(r"used\s*=\s*([\d.]+)M", out)
        return float(m.group(1)) if m else -1
    except Exception:
        return -1

# Test matrix: (model, num_ctx, input_tokens_target)
CONFIGS = [
    ("gemma4-e4b-q4",  8192,  6500),
    ("gemma4-e4b-q4", 16384, 14500),
    ("gemma4-e4b-q4", 32768, 30000),
    ("gemma4-e4b-q4", 65536, 60000),
    ("gemma4-12b-q4",  8192,  6500),
    ("gemma4-12b-q4", 16384, 14500),
    ("gemma4-12b-q4", 32768, 30000),
]

print(f"Source text chars: {len(TEXT)}  est tokens: {int(len(TEXT)/CHARS_PER_TOK)}")

results = []
for model, num_ctx, target_in in CONFIGS:
    print(f"\n=== {model}  num_ctx={num_ctx}  target_input={target_in} tok ===")
    # take first N tokens, decode back to text
    # leave room for prompt suffix (~80 tok) + output (512 tok)
    safe_in = min(target_in, num_ctx - 700)
    truncated = truncate_to_target_tokens(TEXT, safe_in)
    prompt = truncated + PROMPT_SUFFIX
    swap_before = swap_used_mb()
    mem_before = mem_pressure_pct()
    print(f"  mem before: {mem_before}%  swap: {swap_before:.0f} MB")
    try:
        r = call(model, prompt, num_ctx, num_predict=512)
        gen_tok_s = r["eval_count"] * 1000 / max(r["eval_ms"], 1)
        prompt_tok_s = r["prompt_eval_count"] * 1000 / max(r["prompt_eval_ms"], 1)
        ttft_s = (r["load_ms"] + r["prompt_eval_ms"]) / 1000
        mem_after = mem_pressure_pct()
        swap_after = swap_used_mb()
        row = {
            "model": model, "num_ctx": num_ctx,
            "in_tok": r["prompt_eval_count"], "out_tok": r["eval_count"],
            "ttft_s": round(ttft_s, 2),
            "prompt_tok_s": round(prompt_tok_s, 1),
            "gen_tok_s": round(gen_tok_s, 2),
            "wall_s": round(r["wall_s"], 1),
            "mem_pct_after": mem_after,
            "swap_after_mb": round(swap_after, 0),
            "swap_delta_mb": round(swap_after - swap_before, 0),
            "preview": r["response_preview"],
        }
        results.append(row)
        print(f"  in={row['in_tok']} out={row['out_tok']} ttft={ttft_s:.1f}s prompt={prompt_tok_s:.0f} t/s gen={gen_tok_s:.2f} t/s wall={r['wall_s']:.0f}s mem={mem_after}% swap+={row['swap_delta_mb']:.0f}MB")
    except Exception as e:
        print(f"  FAILED: {e}")
        results.append({"model": model, "num_ctx": num_ctx, "error": str(e)})

with open(str(Path(__file__).parent / "data" / "longctx-results.json"),"w") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)
print("\nDONE. results written.")
