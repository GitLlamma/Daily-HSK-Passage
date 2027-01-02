"""Adapter for Hanly progress exports: returns every word present, ignoring progress."""
import json
import re
from pathlib import Path

HANLY_DIR = Path(__file__).resolve().parent.parent / "hanly"
HANZI = re.compile(r"[\u4e00-\u9fff]+")


def parse(progress):
    """Keys are words, radicals/strokes, or '<word>_reverse' duplicates; keep real hanzi words."""
    words = set()
    for key in progress:
        word = key.removesuffix("_reverse")
        if HANZI.fullmatch(word):
            words.add(word)
    return words


def load(directory=HANLY_DIR):
    """Read the newest export (by filename, which embeds a timestamp) in hanly/."""
    files = sorted(Path(directory).glob("learning_progress_export*"))
    if not files:
        return set()
    return parse(json.loads(files[-1].read_text(encoding="utf-8")))
