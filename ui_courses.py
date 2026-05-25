"""Courses: import playlists, edit lessons, tasks, segments, due dates."""
import threading
from datetime import date

import customtkinter as ctk
from tkinter import messagebox

import db
import theme
from playlist import PlaylistError, fetch_playlist_videos, is_fetchable_url
from utils import fmt_time, parse_time
from widgets import card, pill_button


def _fill_preview(scroll: ctk.CTkScrollableFrame, videos: list[tuple[str, str]]):
    for w in scroll.winfo_children():
        w.destroy()
    for i, (title, url) in enumerate(videos, 1):
        row = ctk.CTkFrame(scroll, fg_color=theme.BG, corner_radius=6)
        row.pack(fill="x", pady=2)
        line = f"{i}. {title}"
        if len(line) > 72:
            line = line[:69] + "…"
        ctk.CTkLabel(row, text=line, font=theme.FONT_SMALL, anchor="w").pack(anchor="w", padx=8, pady=6)


def _fetch_playlist_async(url: str, status_lbl, load_btn, on_ok, on_err):
    """Run fetch in background; callbacks run on main thread via after()."""
    root = status_lbl.winfo_toplevel()

    def work():
        try:
            videos = fetch_playlist_videos(url)
            root.after(0, lambda: on_ok(videos))
        except PlaylistError as e:
            root.after(0, lambda: on_err(str(e)))
        except Exception as e:
            root.after(0, lambda: on_err(str(e)))
        finally:
            root.after(0, lambda: load_btn.configure(state="normal", text="LOAD PLAYLIST"))

    load_btn.configure(state="disabled", text="Loading…")
    status_lbl.configure(text="Fetching videos…", text_color=theme.BLUE)
    threading.Thread(target=work, daemon=True).start()


class CoursesFrame(ctk.CTkFrame):
    def __init__(self, master, on_course_open, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.on_course_open = on_course_open
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(16, 8))
        ctk.CTkLabel(top, text="Courses", font=theme.FONT_TITLE, text_color=theme.TEXT).pack(side="left")
        pill_button(top, "+ NEW", self._new_course, width=100, height=34).pack(side="right")

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.pack(fill="both", expand=True, padx=20, pady=8)
        self.refresh()

    def refresh(self):
        for w in self.scroll.winfo_children():
            w.destroy()
        courses = db.list_courses()
        if not courses:
            ctk.CTkLabel(
                self.scroll,
                text="No courses yet.\nCreate one and paste your playlist.",
                font=theme.FONT_SMALL,
                text_color=theme.TEXT_MUTED,
            ).pack(pady=40)
            return
        for c in courses:
            self._course_row(c)

    def _course_row(self, c: dict):
        row = card(self.scroll)
        row.pack(fill="x", pady=6)
        inner = ctk.CTkFrame(row, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=12)
        done = c.get("done_count") or 0
        total = c.get("lesson_count") or 0
        ctk.CTkLabel(inner, text=c["name"], font=theme.FONT_BOLD, anchor="w").pack(fill="x")
        ctk.CTkLabel(
            inner, text=f"{done}/{total} videos done", font=theme.FONT_SMALL, text_color=theme.TEXT_MUTED, anchor="w"
        ).pack(fill="x")
        btns = ctk.CTkFrame(inner, fg_color="transparent")
        btns.pack(fill="x", pady=(8, 0))
        pill_button(btns, "Use", lambda i=c["id"]: self._activate(i), width=70, height=30).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            btns, text="Edit", width=70, height=30, fg_color=theme.BORDER, text_color=theme.TEXT,
            command=lambda i=c["id"]: self._edit_course(i),
        ).pack(side="left")

    def _activate(self, course_id: int):
        db.set_active_course(course_id)
        self.on_course_open()

    def _new_course(self):
        dlg = ctk.CTkToplevel(self)
        dlg.title("New course")
        dlg.geometry("500x600")
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()

        pending: list[tuple[str, str]] = []

        ctk.CTkLabel(dlg, text="Course name", font=theme.FONT_BOLD).pack(anchor="w", padx=20, pady=(16, 4))
        name_e = ctk.CTkEntry(dlg, width=440, placeholder_text="How to make a coding game")
        name_e.pack(padx=20)

        ctk.CTkLabel(dlg, text="Playlist link", font=theme.FONT_BOLD).pack(anchor="w", padx=20, pady=(14, 4))
        ctk.CTkLabel(
            dlg, text="Paste a YouTube playlist URL, then Load.",
            font=theme.FONT_SMALL, text_color=theme.TEXT_MUTED,
        ).pack(anchor="w", padx=20)
        url_row = ctk.CTkFrame(dlg, fg_color="transparent")
        url_row.pack(fill="x", padx=20, pady=6)
        url_e = ctk.CTkEntry(url_row, width=300, placeholder_text="https://youtube.com/playlist?list=...")
        url_e.pack(side="left", padx=(0, 8))
        load_btn = ctk.CTkButton(url_row, text="LOAD PLAYLIST", width=130, fg_color=theme.BLUE)
        load_btn.pack(side="left")
        status_lbl = ctk.CTkLabel(dlg, text="", font=theme.FONT_SMALL, text_color=theme.TEXT_MUTED)
        status_lbl.pack(anchor="w", padx=20)

        ctk.CTkLabel(dlg, text="Videos", font=theme.FONT_BOLD).pack(anchor="w", padx=20, pady=(10, 4))
        preview = ctk.CTkScrollableFrame(dlg, width=440, height=240)
        preview.pack(padx=20, pady=4)
        ctk.CTkLabel(
            preview, text="Load a playlist to see videos here.",
            font=theme.FONT_SMALL, text_color=theme.TEXT_MUTED,
        ).pack(pady=20)

        def on_loaded(videos: list[tuple[str, str]]):
            nonlocal pending
            pending = videos
            _fill_preview(preview, videos)
            status_lbl.configure(text=f"{len(videos)} videos loaded", text_color=theme.GREEN)
            if not name_e.get().strip() and videos:
                name_e.insert(0, "Imported playlist")

        def on_fail(msg: str):
            status_lbl.configure(text=msg[:80], text_color="#FF4B4B")
            messagebox.showerror("DUONO", msg)

        def do_load():
            url = url_e.get().strip()
            if not is_fetchable_url(url):
                messagebox.showwarning("DUONO", "Paste a YouTube playlist or video URL first.")
                return
            _fetch_playlist_async(url, status_lbl, load_btn, on_loaded, on_fail)

        load_btn.configure(command=do_load)

        ctk.CTkLabel(
            dlg,
            text="Or paste lines manually below (Title | URL)",
            font=theme.FONT_SMALL, text_color=theme.TEXT_MUTED,
        ).pack(anchor="w", padx=20, pady=(8, 4))
        txt = ctk.CTkTextbox(dlg, width=440, height=60)
        txt.pack(padx=20)

        def save():
            name = name_e.get().strip()
            if not name:
                messagebox.showwarning("DUONO", "Enter a course name.")
                return
            cid = db.create_course(name, url_e.get().strip())
            n = 0
            if pending:
                n = db.import_video_pairs(cid, pending)
            else:
                lines = [ln for ln in txt.get("1.0", "end").splitlines() if ln.strip()]
                if lines:
                    n = db.import_lessons_bulk(cid, lines)
            if n:
                messagebox.showinfo("DUONO", f"Added {n} videos.")
            dlg.destroy()
            self.refresh()
            self._edit_course(cid)

        pill_button(dlg, "CREATE COURSE", save, width=440).pack(pady=16)

    def _edit_course(self, course_id: int):
        course = db.get_course(course_id)
        if not course:
            return
        dlg = ctk.CTkToplevel(self)
        dlg.title(course["name"])
        dlg.geometry("560x640")
        dlg.transient(self.winfo_toplevel())

        top = ctk.CTkFrame(dlg, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=12)
        ctk.CTkLabel(top, text=course["name"], font=theme.FONT_TITLE).pack(side="left")
        pill_button(top, "Use course", lambda: (db.set_active_course(course_id), dlg.destroy(), self.on_course_open()), width=100, height=32).pack(side="right")

        import_row = ctk.CTkFrame(dlg, fg_color="transparent")
        import_row.pack(fill="x", padx=16, pady=(0, 8))
        url_e = ctk.CTkEntry(import_row, width=320, placeholder_text="Paste playlist URL…")
        if course.get("source_url"):
            url_e.insert(0, course["source_url"])
        url_e.pack(side="left", padx=(0, 8))
        edit_status = ctk.CTkLabel(dlg, text="", font=theme.FONT_SMALL, text_color=theme.TEXT_MUTED)
        edit_status.pack(anchor="w", padx=16)

        scroll = ctk.CTkScrollableFrame(dlg, height=340)
        scroll.pack(fill="both", expand=True, padx=16, pady=4)

        def refresh_list():
            for w in scroll.winfo_children():
                w.destroy()
            for i, les in enumerate(db.list_lessons(course_id)):
                row = ctk.CTkFrame(scroll, fg_color=theme.BG, corner_radius=8)
                row.pack(fill="x", pady=3)
                done = "✓ " if les["completed_at"] else ""
                due = ""
                if les.get("target_date"):
                    due = f" · due {les['target_date']}"
                ctk.CTkLabel(
                    row, text=f"{i + 1}. {done}{les['title']}{due}", anchor="w", wraplength=400
                ).pack(side="left", padx=10, pady=10)
                ctk.CTkButton(
                    row, text="Edit", width=56, height=28, fg_color=theme.BLUE,
                    command=lambda lid=les["id"]: open_lesson(lid),
                ).pack(side="right", padx=8, pady=6)

        def open_lesson(lesson_id: int):
            LessonEditorDialog(dlg, lesson_id, on_save=refresh_list)

        refresh_list()

        def on_edit_loaded(videos: list[tuple[str, str]]):
            existing = len(db.list_lessons(course_id))
            if existing:
                choice = messagebox.askyesnocancel(
                    "Import playlist",
                    f"This course has {existing} videos.\n\n"
                    "Yes = replace all with playlist\n"
                    "No = add playlist videos to the end\n"
                    "Cancel = stop",
                )
                if choice is None:
                    edit_status.configure(text="Import cancelled")
                    return
                if choice:
                    db.clear_lessons(course_id)
            n = db.import_video_pairs(course_id, videos)
            db.update_course_source_url(course_id, url_e.get().strip())
            refresh_list()
            edit_status.configure(text=f"{n} videos imported", text_color=theme.GREEN)
            messagebox.showinfo("DUONO", f"Imported {n} videos.")

        def on_edit_fail(msg: str):
            edit_status.configure(text="Import failed", text_color="#FF4B4B")
            messagebox.showerror("DUONO", msg)

        def load_into_course():
            url = url_e.get().strip()
            if not is_fetchable_url(url):
                messagebox.showwarning("DUONO", "Paste a YouTube playlist or video URL.")
                return
            _fetch_playlist_async(url, edit_status, edit_load_btn, on_edit_loaded, on_edit_fail)

        edit_load_btn = ctk.CTkButton(import_row, text="LOAD PLAYLIST", width=120, fg_color=theme.BLUE, command=load_into_course)
        edit_load_btn.pack(side="left")

        add_row = ctk.CTkFrame(dlg, fg_color="transparent")
        add_row.pack(fill="x", padx=16, pady=8)
        t_e = ctk.CTkEntry(add_row, placeholder_text="Video title", width=200)
        t_e.pack(side="left", padx=(0, 6))
        u_e = ctk.CTkEntry(add_row, placeholder_text="URL", width=200)
        u_e.pack(side="left", padx=6)

        def add_one():
            if not t_e.get().strip():
                return
            db.add_lesson(course_id, t_e.get().strip(), u_e.get().strip())
            t_e.delete(0, "end")
            u_e.delete(0, "end")
            refresh_list()

        ctk.CTkButton(add_row, text="+ Video", command=add_one, fg_color=theme.GREEN, width=80).pack(side="left", padx=8)

        def paste_more():
            win = ctk.CTkToplevel(dlg)
            win.title("Paste videos")
            win.geometry("440x320")
            tb = ctk.CTkTextbox(win, width=400, height=200)
            tb.pack(padx=20, pady=16)
            def go():
                n = db.import_lessons_bulk(course_id, tb.get("1.0", "end").splitlines())
                win.destroy()
                refresh_list()
                messagebox.showinfo("DUONO", f"Added {n} videos.")
            pill_button(win, "ADD", go, width=160).pack(pady=8)

        ctk.CTkButton(dlg, text="Paste more lines…", command=paste_more, fg_color=theme.BORDER, text_color=theme.TEXT).pack(anchor="w", padx=16)
        ctk.CTkButton(
            dlg, text="Delete course", fg_color="#FF4B4B",
            command=lambda: self._delete_course(course_id, dlg),
        ).pack(pady=8)

    def _delete_course(self, course_id: int, dlg):
        if messagebox.askyesno("Delete", "Delete this course and all its videos?"):
            db.delete_course(course_id)
            dlg.destroy()
            self.refresh()


class LessonEditorDialog:
    """Edit one video: due date, notes, segments, custom tasks."""

    def __init__(self, parent, lesson_id: int, on_save=None):
        self.lesson_id = lesson_id
        self.on_save = on_save
        les = db.get_lesson(lesson_id)
        if not les:
            return

        self.win = ctk.CTkToplevel(parent)
        self.win.title(f"Edit — {les['title'][:40]}")
        self.win.geometry("500x580")
        self.win.transient(parent)
        self.win.grab_set()

        ctk.CTkLabel(self.win, text="Title", font=theme.FONT_BOLD).pack(anchor="w", padx=16, pady=(12, 2))
        self.title_e = ctk.CTkEntry(self.win, width=460)
        self.title_e.insert(0, les["title"])
        self.title_e.pack(padx=16)

        ctk.CTkLabel(self.win, text="Video URL", font=theme.FONT_SMALL, text_color=theme.TEXT_MUTED).pack(anchor="w", padx=16, pady=(8, 2))
        self.url_e = ctk.CTkEntry(self.win, width=460)
        self.url_e.insert(0, les.get("url") or "")
        self.url_e.pack(padx=16)

        ctk.CTkLabel(self.win, text="Complete by (YYYY-MM-DD)", font=theme.FONT_SMALL, text_color=theme.TEXT_MUTED).pack(
            anchor="w", padx=16, pady=(8, 2)
        )
        self.date_e = ctk.CTkEntry(self.win, width=160, placeholder_text="2026-06-15")
        if les.get("target_date"):
            self.date_e.insert(0, les["target_date"])
        self.date_e.pack(anchor="w", padx=16)

        ctk.CTkLabel(self.win, text="Notes", font=theme.FONT_SMALL, text_color=theme.TEXT_MUTED).pack(anchor="w", padx=16, pady=(8, 2))
        self.notes_e = ctk.CTkTextbox(self.win, width=460, height=50)
        self.notes_e.insert("1.0", les.get("notes") or "")
        self.notes_e.pack(padx=16)

        ctk.CTkLabel(self.win, text="Segments (for long single file)", font=theme.FONT_BOLD).pack(anchor="w", padx=16, pady=(12, 4))
        self.seg_box = ctk.CTkFrame(self.win, fg_color=theme.BG, corner_radius=8)
        self.seg_box.pack(fill="x", padx=16, pady=4)
        seg_in = ctk.CTkFrame(self.win, fg_color="transparent")
        seg_in.pack(fill="x", padx=16)
        self.seg_title = ctk.CTkEntry(seg_in, placeholder_text="Part name", width=120)
        self.seg_title.pack(side="left", padx=2)
        self.seg_start = ctk.CTkEntry(seg_in, placeholder_text="0:00", width=70)
        self.seg_start.pack(side="left", padx=2)
        self.seg_end = ctk.CTkEntry(seg_in, placeholder_text="15:00", width=70)
        self.seg_end.pack(side="left", padx=2)
        ctk.CTkButton(seg_in, text="+", width=36, command=self._add_segment, fg_color=theme.TEAL).pack(side="left", padx=4)

        ctk.CTkLabel(self.win, text="Your tasks", font=theme.FONT_BOLD).pack(anchor="w", padx=16, pady=(12, 4))
        self.task_box = ctk.CTkFrame(self.win, fg_color=theme.BG, corner_radius=8)
        self.task_box.pack(fill="x", padx=16, pady=4)
        task_in = ctk.CTkFrame(self.win, fg_color="transparent")
        task_in.pack(fill="x", padx=16)
        self.task_e = ctk.CTkEntry(task_in, placeholder_text="e.g. Build health bar in Godot", width=360)
        self.task_e.pack(side="left", padx=(0, 6))
        ctk.CTkButton(task_in, text="+", width=36, command=self._add_task, fg_color=theme.GREEN).pack(side="left")

        pill_button(self.win, "SAVE", self._save, width=200).pack(pady=16)
        self._refresh_segments()
        self._refresh_tasks()

    def _refresh_segments(self):
        for w in self.seg_box.winfo_children():
            w.destroy()
        for s in db.list_segments(self.lesson_id):
            r = ctk.CTkFrame(self.seg_box, fg_color="transparent")
            r.pack(fill="x", padx=8, pady=2)
            ctk.CTkLabel(
                r, text=f"{s['title']} ({fmt_time(s['start_sec'])}–{fmt_time(s['end_sec'])})", font=theme.FONT_SMALL
            ).pack(side="left")
            ctk.CTkButton(r, text="×", width=28, height=24, fg_color=theme.BORDER, command=lambda sid=s["id"]: self._del_seg(sid)).pack(side="right")

    def _refresh_tasks(self):
        for w in self.task_box.winfo_children():
            w.destroy()
        for t in db.list_tasks(self.lesson_id):
            r = ctk.CTkFrame(self.task_box, fg_color="transparent")
            r.pack(fill="x", padx=8, pady=2)
            var = ctk.BooleanVar(value=bool(t["done"]))
            ctk.CTkCheckBox(
                r, text=t["text"], variable=var,
                command=lambda tid=t["id"], v=var: db.toggle_task(tid, v.get()),
            ).pack(side="left")
            ctk.CTkButton(r, text="×", width=28, height=24, fg_color=theme.BORDER, command=lambda tid=t["id"]: self._del_task(tid)).pack(side="right")

    def _add_segment(self):
        try:
            s = parse_time(self.seg_start.get().strip() or "0")
            e = parse_time(self.seg_end.get().strip() or "0")
        except ValueError:
            messagebox.showwarning("DUONO", "Use MM:SS for times.")
            return
        title = self.seg_title.get().strip() or "Segment"
        db.add_segment(self.lesson_id, title, s, e)
        self.seg_title.delete(0, "end")
        self.seg_start.delete(0, "end")
        self.seg_end.delete(0, "end")
        self._refresh_segments()

    def _del_seg(self, sid):
        db.delete_segment(sid)
        self._refresh_segments()

    def _add_task(self):
        text = self.task_e.get().strip()
        if not text:
            return
        db.add_task(self.lesson_id, text)
        self.task_e.delete(0, "end")
        self._refresh_tasks()

    def _del_task(self, tid):
        db.delete_task(tid)
        self._refresh_tasks()

    def _save(self):
        d = self.date_e.get().strip() or None
        if d:
            try:
                date.fromisoformat(d)
            except ValueError:
                messagebox.showwarning("DUONO", "Date must be YYYY-MM-DD")
                return
        db.update_lesson(
            self.lesson_id,
            self.title_e.get().strip(),
            self.url_e.get().strip(),
            d,
            self.notes_e.get("1.0", "end").strip(),
        )
        if self.on_save:
            self.on_save()
        self.win.destroy()
