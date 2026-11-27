#!/usr/bin/env python3
"""Call one ollama model on one file (image or audio) with a strict transcribe prompt, temperature 0, fixed seed.

    ollama_call.py ocr   <model> <image>  [keep_alive]
    ollama_call.py audio <model> <audio>  [keep_alive]

Prints JSON: text, load_s, total_s, eval_count, prompt_eval_count, raw (the response metadata).
"""
import base64, json, sys, time
import requests

OCR_PROMPT = "Transcribe all text in this image exactly as written, line by line. Output only the text."
AUD_PROMPT = "Transcribe this audio exactly as spoken, in the language spoken. Do not translate. Output only the transcript."


def audio_call(model, path, keep):
    """ollama's native /api/chat ignores an `audio` field (the model answers "please provide the audio"); the OpenAI-compatible
    /v1/chat/completions endpoint accepts an `input_audio` part (wav) and gemma4 transcribes it."""
    import subprocess, tempfile
    with tempfile.TemporaryDirectory() as t:
        w = f"{t}/a.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", path, "-ar", "16000", "-ac", "1", w], check=True)
        b64 = base64.b64encode(open(w, "rb").read()).decode()
    body = {"model": model, "stream": False, "temperature": 0, "seed": 42, "max_tokens": 1024,
            "messages": [{"role": "user", "content": [{"type": "text", "text": AUD_PROMPT},
                                                      {"type": "input_audio", "input_audio": {"data": b64, "format": "wav"}}]}]}
    t0 = time.time()
    r = requests.post("http://localhost:11434/v1/chat/completions", json=body, timeout=1800)
    dt = time.time() - t0
    if r.status_code != 200:
        print(json.dumps({"error": r.text[:400], "status": r.status_code})); sys.exit(1)
    j = r.json()
    print(json.dumps({"text": j["choices"][0]["message"]["content"], "wall_s": dt, "load_s": 0.0, "total_s": dt,
                      "eval_count": j["usage"]["completion_tokens"], "prompt_eval_count": j["usage"]["prompt_tokens"]}, ensure_ascii=False))


def main():
    mode, model, path = sys.argv[1:4]
    keep = sys.argv[4] if len(sys.argv) > 4 else "5m"
    if mode == "audio":
        return audio_call(model, path, keep)
    b64 = base64.b64encode(open(path, "rb").read()).decode()
    msg = {"role": "user", "content": OCR_PROMPT if mode == "ocr" else AUD_PROMPT}
    msg["images" if mode == "ocr" else "audio"] = [b64]
    body = {"model": model, "messages": [msg], "stream": False, "keep_alive": keep,
            "options": {"temperature": 0, "seed": 42, "num_predict": 4096, "num_ctx": 8192}}
    if mode == "ocr":
        body["think"] = False
        # qwen3-vl:4b is the "thinking" build and ignores think=false (it spends thousands of tokens reasoning and can
        # run out of budget before answering). An assistant prefill with an empty think block turns thinking off.
        if "qwen3-vl" in model:
            body["messages"].append({"role": "assistant", "content": "<think>\n\n</think>\n\n"})
    t = time.time()
    r = requests.post("http://localhost:11434/api/chat", json=body, timeout=1800)
    dt = time.time() - t
    j = r.json()
    if r.status_code != 200:
        print(json.dumps({"error": j, "status": r.status_code})); sys.exit(1)
    print(json.dumps({"text": j["message"]["content"], "thinking": j["message"].get("thinking", ""), "wall_s": dt,
                      "load_s": j.get("load_duration", 0) / 1e9, "total_s": j.get("total_duration", 0) / 1e9,
                      "eval_count": j.get("eval_count"), "prompt_eval_count": j.get("prompt_eval_count")}, ensure_ascii=False))


main()
