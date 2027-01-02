# Daily HSK Passage

A daily HSK 3.0 level 1 reading passage with audio and tap-to-translate.

```
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python scripts/fetch_data.py          # HSK list + CC-CEDICT into data/
export GEMINI_API_KEY=...             # free key from aistudio.google.com
python scripts/generate.py ["topic"]  # writes site/passages/YYYY-MM-DD.{json,mp3}
python -m http.server -d site         # open http://localhost:8000
```

Daily automation: add `GEMINI_API_KEY` as a repo secret; `.github/workflows/daily.yml` runs at 05:00 UTC.
Note: GitHub Pages on a private repo needs a paid plan; Cloudflare Pages can serve `site/` for free.

Vocabulary = HSK 1 ∪ your Hanly words: put the export JSON in `hanly/` (see `hanly/README.md`), commit, push.
