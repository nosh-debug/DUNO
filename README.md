# DUONO

Simple local desktop tracker for online courses — import a playlist, set due dates and tasks per video, clock in, track progress.

## Run

```bash
cd /Users/Noshy/DUONO
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Use

1. **Courses** → **+ NEW** — paste a **YouTube playlist URL** → **LOAD PLAYLIST** (fills the video list). Or paste lines manually (`Title | https://...`).
2. **Edit** on a course → **Edit** each video: due date, notes, segments, your own tasks.
3. **Use** — sets active course.
4. **Home** — progress path; **Today** — clock in, open video, check tasks, **MARK VIDEO DONE**.

Data: `duono.db` in this folder.
