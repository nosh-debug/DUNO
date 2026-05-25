# DUONO 🎯

DUONO is a simple, local desktop tracker for online courses. It helps you stay accountable by letting you import playlists, set due dates, break videos down into tasks, clock in, and track your learning progress.

---

## How to Install and Run

Open your terminal and run these commands step-by-step:

```bash
# 1. Move into the project folder
cd DUONO

# 2. Activate the virtual environment
source .venv/bin/activate

# 3. Install the required tools
pip install -r requirements.txt

# 4. Start the app
python main.py
How to Use DUONO
Add a Course: Go to Courses → + NEW. Paste a YouTube playlist URL and click LOAD PLAYLIST to automatically pull the videos. (Or paste lines manually using the Title | Link format).

Plan Your Study: Click Edit on a course to change details for each video, like setting due dates, writing notes, or breaking a video down into smaller tasks.

Focus: Click Use on the course you want to work on right now.

Track Your Progress:

Home: View your overall progress path.

Today: Clock in, launch your video, check off your tasks, and click MARK VIDEO DONE.

Data & Privacy
All of your data stays 100% private and is saved locally in a file named duono.db inside this folder.


---

### How to send this update to GitHub:
Once you have saved that file in Cursor, just run these last 3 lines in your Cursor terminal to push it live:

```bash
git add README.md
git commit -m "docs: clean up readme"
git push
