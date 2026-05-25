"""Today: clock in, current video, tasks, mark done."""
from datetime import datetime

import customtkinter as ctk

import db
import theme
from utils import fmt_time
from video_player import EmbeddedPlayer
from widgets import card, pill_button, success_bar


class TodayFrame(ctk.CTkFrame):
    def __init__(self, master, on_refresh_home, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.on_refresh_home = on_refresh_home
        self.session_id = None
        self.clock_start = None
        self.timer_job = None
        self._current_lesson = None
        self._overlay = None
        self._loaded_lesson_id = None
        self._build()

    def _build(self):
        ctk.CTkLabel(self, text="Today", font=theme.FONT_TITLE, text_color=theme.TEXT).pack(anchor="w", padx=20, pady=(16, 8))

        clock = card(self)
        clock.pack(fill="x", padx=20, pady=6)
        row = ctk.CTkFrame(clock, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=14)
        self.clock_lbl = ctk.CTkLabel(row, text="Not clocked in", font=theme.FONT_BOLD)
        self.clock_lbl.pack(side="left")
        self.timer_lbl = ctk.CTkLabel(row, text="0:00", font=theme.FONT_TITLE, text_color=theme.ORANGE)
        self.timer_lbl.pack(side="right")
        self.clock_btn = pill_button(clock, "CLOCK IN", self._toggle_clock, width=300)
        self.clock_btn.pack(padx=16, pady=(0, 14))

        self.work = card(self)
        self.work.pack(fill="both", expand=True, padx=20, pady=8)
        self.title_lbl = ctk.CTkLabel(self.work, text="", font=theme.FONT_BOLD, wraplength=520, justify="left")
        self.title_lbl.pack(anchor="w", padx=16, pady=(14, 4))
        self.meta_lbl = ctk.CTkLabel(self.work, text="", font=theme.FONT_SMALL, text_color=theme.TEXT_MUTED, wraplength=520, justify="left")
        self.meta_lbl.pack(anchor="w", padx=16)

        self.player = EmbeddedPlayer(self.work, height=300)
        self.player.pack(fill="x", padx=16, pady=10)

        ctk.CTkLabel(self.work, text="Your tasks", font=theme.FONT_BOLD).pack(anchor="w", padx=16, pady=(8, 4))
        self.tasks_frame = ctk.CTkFrame(self.work, fg_color=theme.BG, corner_radius=8)
        self.tasks_frame.pack(fill="x", padx=16, pady=4)

        self.done_btn = ctk.CTkButton(
            self.work, text="MARK VIDEO DONE", font=theme.FONT_BTN, height=theme.BTN_HEIGHT,
            fg_color=theme.LOCKED, text_color=theme.LOCKED_TEXT, state="disabled",
            command=self._complete,
        )
        self.done_btn.pack(fill="x", padx=16, pady=16)
        self.refresh()

    def refresh(self):
        open_sess = db.get_open_session()
        if open_sess:
            self.session_id = open_sess["id"]
            self.clock_start = datetime.fromisoformat(open_sess["started_at"])
            self.clock_lbl.configure(text="Clocked in")
            self.clock_btn.configure(text="CLOCK OUT", fg_color=theme.ORANGE, hover_color="#E08600")
            self._tick()
        else:
            self.session_id = None
            self.clock_start = None
            if self.timer_job:
                self.after_cancel(self.timer_job)
                self.timer_job = None
            self.clock_lbl.configure(text="Not clocked in")
            self.timer_lbl.configure(text="0:00")
            self.clock_btn.configure(text="CLOCK IN", fg_color=theme.GREEN, hover_color=theme.GREEN_SHADOW)

        for w in self.tasks_frame.winfo_children():
            w.destroy()

        cid = db.get_active_course_id()
        lesson = db.next_lesson(cid) if cid else None
        self._current_lesson = lesson

        if not cid:
            self.title_lbl.configure(text="Pick a course first")
            self.meta_lbl.configure(text="Go to Courses and tap Use.")
            self._loaded_lesson_id = None
            self.player.stop()
            self._enable_done(False)
            return

        course = db.get_course(cid)
        if not lesson:
            self.title_lbl.configure(text=f"{course['name']} — finished!")
            self.meta_lbl.configure(text="")
            self._loaded_lesson_id = None
            self.player.stop()
            self._enable_done(False)
            return

        due = f"Due: {lesson['target_date']}\n" if lesson.get("target_date") else ""
        notes = (lesson.get("notes") or "").strip()
        meta = due + (notes + "\n" if notes else "")
        segs = db.list_segments(lesson["id"])
        if segs:
            meta += "Segments: " + ", ".join(f"{s['title']} ({fmt_time(s['start_sec'])}–{fmt_time(s['end_sec'])})" for s in segs)
        elif lesson.get("url"):
            meta += lesson["url"]

        self.title_lbl.configure(text=lesson["title"])
        self.meta_lbl.configure(text=meta.strip() or "—")
        play_target = lesson.get("url") or course.get("video_path") or ""
        self._play_target = play_target
        if play_target:
            if self._loaded_lesson_id != lesson["id"]:
                self._loaded_lesson_id = lesson["id"]
            self.player.load(play_target)
        elif not play_target:
            self._loaded_lesson_id = None
            self.player.stop()

        tasks = db.list_tasks(lesson["id"])
        if not tasks:
            ctk.CTkLabel(self.tasks_frame, text="(no tasks — add them in Courses → Edit video)", font=theme.FONT_SMALL, text_color=theme.TEXT_MUTED).pack(padx=10, pady=8)
        for t in tasks:
            var = ctk.BooleanVar(value=bool(t["done"]))
            ctk.CTkCheckBox(
                self.tasks_frame, text=t["text"], variable=var,
                command=lambda tid=t["id"], v=var: db.toggle_task(tid, v.get()),
            ).pack(anchor="w", padx=12, pady=4)

        self._enable_done(True)

    def _enable_done(self, on: bool):
        if on:
            self.done_btn.configure(state="normal", fg_color=theme.GREEN, text_color=theme.WHITE, hover_color=theme.GREEN_SHADOW)
        else:
            self.done_btn.configure(state="disabled", fg_color=theme.LOCKED, text_color=theme.LOCKED_TEXT)

    def _toggle_clock(self):
        if self.session_id:
            db.end_session(self.session_id)
            self.refresh()
        else:
            cid = db.get_active_course_id()
            les = db.next_lesson(cid) if cid else None
            self.session_id = db.start_session(cid, les["id"] if les else None)
            self.clock_start = datetime.now()
            self.refresh()

    def _tick(self):
        if not self.clock_start:
            return
        e = int((datetime.now() - self.clock_start).total_seconds())
        m, s = divmod(e, 60)
        self.timer_lbl.configure(text=f"{m}:{s:02d}")
        self.timer_job = self.after(1000, self._tick)

    def _complete(self):
        if not self._current_lesson:
            return
        if not db.complete_lesson(self._current_lesson["id"]):
            return

        def cont():
            if self._overlay:
                self._overlay.destroy()
                self._overlay = None
            self.refresh()
            self.on_refresh_home()

        if self._overlay:
            self._overlay.destroy()
        self._overlay = success_bar(self, "Done! Keep going.", cont)
        self._overlay.pack(side="bottom", fill="x")
