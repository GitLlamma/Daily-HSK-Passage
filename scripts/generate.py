"""Generate today's HSK 1 passage: LLM -> validate -> annotate -> audio."""
import asyncio
import datetime as dt
import gzip
import json
import os
import re
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import edge_tts
import jieba
import requests
from hanly import load as load_hanly
from pypinyin import Style, lazy_pinyin

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
MIN_COVERAGE = 0.92
MAX_TRIES = 5
RETRYABLE = {429, 500, 502, 503, 504}
VOICE = "zh-CN-XiaoxiaoNeural"
API = "https://generativelanguage.googleapis.com/v1beta"
WORD = re.compile(r"[\u4e00-\u9fff]+")
FLASH = re.compile(r"^models/gemini-(\d+(?:\.\d+)*)-flash(-lite)?$")

hsk1 = set(json.loads((ROOT / "data/hsk1.json").read_text())) | load_hanly()
with gzip.open(ROOT / "data/cedict.json.gz", "rt", encoding="utf-8") as f:
    cedict = json.load(f)
for w in hsk1:
    jieba.add_word(w)


def pick_models():
    """Model IDs get retired often, so use GEMINI_MODEL or the stable Flash models."""
    if os.environ.get("GEMINI_MODEL"):
        return [os.environ["GEMINI_MODEL"]]
    r = requests.get(f"{API}/models", params={"key": os.environ["GEMINI_API_KEY"], "pageSize": 200}, timeout=60)
    r.raise_for_status()
    found = []
    for m in r.json().get("models", []):
        match = FLASH.match(m["name"])
        if match and "generateContent" in m.get("supportedGenerationMethods", []):
            version = tuple(-int(x) for x in match.group(1).split("."))
            found.append((bool(match.group(2)), version, m["name"].removeprefix("models/")))
    if not found:
        sys.exit("No stable Gemini Flash model available; set GEMINI_MODEL")
    # Full Flash models newest first, then Flash-Lite, which has separate capacity
    return [name for _, _, name in sorted(found)]


def ask_llm(models, topic, feedback):
    prompt = (
        f"Write a short, natural story in simplified Mandarin (100-150 characters) about: {topic}.\n"
        "Use ONLY words from this vocabulary list (HSK 3.0 level 1 plus the learner's known words), plus names and numbers:\n"
        f"{'、'.join(sorted(hsk1))}\n"
        f"{feedback}"
        'Reply as JSON: {"title": "...", "text": "...", "english": "full English translation"}'
    )
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    for model in models:
        for attempt in range(4):
            try:
                r = requests.post(
                    f"{API}/models/{model}:generateContent",
                    params={"key": os.environ["GEMINI_API_KEY"]},
                    json=body,
                    timeout=60,
                )
            except (requests.Timeout, requests.ConnectionError) as e:
                print(f"{model}: {type(e).__name__}, attempt {attempt + 1}")
                time.sleep(5 * 2**attempt)
                continue
            if r.status_code in RETRYABLE:
                print(f"{model}: HTTP {r.status_code}, attempt {attempt + 1}")
                time.sleep(5 * 2**attempt)
                continue
            if r.status_code == 404:
                print(f"{model}: not available, trying the next model")
                break
            r.raise_for_status()
            return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
    sys.exit("All Gemini models are unavailable; try again later")


def is_known(tok):
    return tok in hsk1 or all(c in hsk1 for c in tok)


def coverage(text):
    toks = [t for t in jieba.lcut(text) if WORD.fullmatch(t)]
    unknown = sorted({t for t in toks if not is_known(t)})
    known = sum(is_known(t) for t in toks)
    return (known / len(toks) if toks else 0), unknown


def annotate(text):
    out = []
    for tok in jieba.lcut(text):
        if not WORD.fullmatch(tok):
            out.append({"t": tok})
            continue
        entry = cedict.get(tok)
        out.append({
            "t": tok,
            "py": " ".join(lazy_pinyin(tok, style=Style.TONE)),
            "en": "; ".join(entry[0]["defs"]) if entry else "",
            "new": not is_known(tok),
        })
    return out


async def tts(text, path):
    await edge_tts.Communicate(text, VOICE).save(str(path))


def main():
    topic = sys.argv[1] if len(sys.argv) > 1 else "an everyday situation (food, school, family, weather or shopping)"
    feedback = ""
    models = pick_models()
    print(f"models: {models}")
    for _ in range(MAX_TRIES):
        passage = ask_llm(models, topic, feedback)
        cov, unknown = coverage(passage["text"])
        print(f"coverage {cov:.0%}, unknown: {unknown}")
        if cov >= MIN_COVERAGE:
            break
        feedback = f"Previous attempt used words outside the list: {'、'.join(unknown)}. Avoid them.\n"
    today = dt.datetime.now(ZoneInfo("America/Denver")).date().isoformat()
    (SITE / "passages").mkdir(parents=True, exist_ok=True)
    asyncio.run(tts(passage["text"], SITE / "passages" / f"{today}.mp3"))
    data = {
        "date": today,
        "generated": int(time.time()),
        "title": passage["title"],
        "english": passage["english"],
        "coverage": round(cov, 3),
        "tokens": annotate(passage["text"]),
        "audio": f"passages/{today}.mp3",
    }
    (SITE / "passages" / f"{today}.json").write_text(json.dumps(data, ensure_ascii=False))
    dates = sorted(p.stem for p in (SITE / "passages").glob("*.json") if p.stem != "index")
    (SITE / "passages" / "index.json").write_text(json.dumps(dates[::-1]))


if __name__ == "__main__":
    main()
