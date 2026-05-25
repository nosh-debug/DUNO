"""Home: course progress path."""
import customtkinter as ctk

import db
import theme
from widgets import card, pill_button, section_banner


class HomeFrame(ctk.CTkFrame):
    def __init__(self, master, on_today, on_courses, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.on_today = on_today
        self.on_courses = on_courses
        self._build()

    def _build(self):
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=1)

        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(16, 8), pady=16)
        self.banner_frame = ctk.CTkFrame(left, fg_color="transparent")
        self.banner_frame.pack(fill="x")
        self.path_scroll = ctk.CTkScrollableFrame(left, fg_color="transparent")
        self.path_scroll.pack(fill="both", expand=True, pady=12)

        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 16), pady=16)
        self._action_card(right)
        self._next_card(right)
        self.refresh()

    def _action_card(self, parent):
        c = card(parent)
        c.pack(fill="x", pady=(0, 12))
        pill_button(c, "GO TO TODAY", self.on_today, width=180).pack(padx=16, pady=16)

    def _next_card(self, parent):
        c = card(parent)
        c.pack(fill="x")
        ctk.CTkLabel(c, text="Next video", font=theme.FONT_BOLD, text_color=theme.TEXT).pack(anchor="w", padx=16, pady=(12, 4))
        self.next_lbl = ctk.CTkLabel(c, text="—", font=theme.FONT_SMALL, text_color=theme.TEXT_MUTED, wraplength=180, justify="left")
        self.next_lbl.pack(anchor="w", padx=16, pady=(0, 14))

    def refresh(self):
        for w in self.banner_frame.winfo_children():
            w.destroy()
        for w in self.path_scroll.winfo_children():
            w.destroy()

        cid = db.get_active_course_id()
        if not cid:
            empty = card(self.path_scroll)
            empty.pack(fill="x", pady=30, padx=20)
            ctk.CTkLabel(empty, text="No course selected", font=theme.FONT_TITLE).pack(pady=(20, 8))
            ctk.CTkLabel(empty, text="Create or open a course to see your path.", font=theme.FONT_SMALL, text_color=theme.TEXT_MUTED).pack()
            pill_button(empty, "COURSES", self.on_courses, width=200).pack(pady=20)
            self.next_lbl.configure(text="—")
            return

        course = db.get_course(cid)
        lessons = db.list_lessons(cid)
        done = sum(1 for l in lessons if l["completed_at"])
        total = len(lessons)
        pct = int(100 * done / total) if total else 0
        section_banner(self.banner_frame, course["name"], f"{done}/{total} done · {pct}%", theme.GREEN).pack(fill="x")

        if not lessons:
            ctk.CTkLabel(self.path_scroll, text="Add videos in Courses → Edit", text_color=theme.TEXT_MUTED).pack(pady=30)
            self.next_lbl.configure(text="—")
            return

        nxt = db.next_lesson(cid)
        if nxt:
            due = f"\nDue: {nxt['target_date']}" if nxt.get("target_date") else ""
            self.next_lbl.configure(text=f"{nxt['title']}{due}")
        else:
            self.next_lbl.configure(text="Course complete!")

        for i, les in enumerate(lessons):
            self._node(i, les, nxt and les["id"] == nxt["id"])

    def _node(self, index: int, lesson: dict, current: bool):
        row = ctk.CTkFrame(self.path_scroll, fg_color="transparent")
        row.pack(pady=8, padx=(60 if index % 2 else 16, 0))
        done = bool(lesson["completed_at"])
        color = theme.GREEN if done or current else theme.LOCKED
        text = "✓" if done else ("▶" if current else str(index + 1))
        size = 64 if current else 50
        ctk.CTkButton(
            row, text=text, width=size, height=size, corner_radius=size // 2,
            fg_color=color, hover_color=color, text_color=theme.WHITE,
            font=("Arial", 16, "bold"),
            command=self.on_today if current else None,
        ).pack()
        title = lesson["title"][:32] + ("…" if len(lesson["title"]) > 32 else "")
        ctk.CTkLabel(row, text=title, font=theme.FONT_SMALL, text_color=theme.TEXT if (done or current) else theme.LOCKED_TEXT).pack()
