"""Download the HSK 3.0 level 1 word list and CC-CEDICT into data/."""
import gzip
import io
import json
import re
import zipfile
from pathlib import Path

import requests

DATA = Path(__file__).resolve().parent.parent / "data"
HSK_URL = "https://raw.githubusercontent.com/drkameleon/complete-hsk-vocabulary/main/complete.json"
CEDICT_URL = "https://www.mdbg.net/chinese/export/cedict/cedict_1_0_ts_utf-8_mdbg.zip"
LINE = re.compile(r"^(\S+) (\S+) \[([^\]]+)\] /(.+)/$")


def fetch_hsk():
    entries = requests.get(HSK_URL, timeout=60).json()
    words = sorted({e["simplified"] for e in entries if "new-1" in e.get("level", [])})
    (DATA / "hsk1.json").write_text(json.dumps(words, ensure_ascii=False, indent=0))
    print(f"hsk1.json: {len(words)} words")


def fetch_cedict():
    raw = requests.get(CEDICT_URL, timeout=120).content
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        text = z.read(z.namelist()[0]).decode("utf-8")
    out = {}
    for line in text.splitlines():
        m = LINE.match(line)
        if not m:
            continue
        _, simp, pinyin, defs = m.groups()
        out.setdefault(simp, []).append({"pinyin": pinyin, "defs": defs.split("/")[:4]})
    with gzip.open(DATA / "cedict.json.gz", "wt", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print(f"cedict.json.gz: {len(out)} headwords")


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    fetch_hsk()
    fetch_cedict()
