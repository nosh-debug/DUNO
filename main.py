"""DUONO — local desktop learning tracker."""
import customtkinter as ctk

import db
import theme
from ui_courses import CoursesFrame
from ui_home import HomeFrame
from ui_session import TodayFrame

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("green")


class DuonoApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("DUONO")
        self.geometry("1000x680")
        self.minsize(820, 560)
        self.configure(fg_color=theme.BG)
        db.init_db()

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        bar = ctk.CTkFrame(self, height=theme.STATUS_H, fg_color=theme.WHITE, corner_radius=0)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.course_lbl = ctk.CTkLabel(bar, text="No course", font=theme.FONT_BOLD, text_color=theme.TEXT)
        self.course_lbl.pack(side="left", padx=16, pady=10)

        side = ctk.CTkFrame(self, width=theme.SIDEBAR_W, fg_color=theme.WHITE, corner_radius=0)
        side.grid(row=1, column=0, sticky="ns")
        side.grid_propagate(False)

        self.content = ctk.CTkFrame(self, fg_color=theme.BG)
        self.content.grid(row=1, column=1, sticky="nsew")

        self.frames = {}
        self.frames["home"] = HomeFrame(
            self.content, on_today=lambda: self.show("today"), on_courses=lambda: self.show("courses")
        )
        self.frames["courses"] = CoursesFrame(self.content, on_course_open=lambda: self.show("home"))
        self.frames["today"] = TodayFrame(self.content, on_refresh_home=lambda: self._refresh())

        self.nav = {}
        for key, label in [("home", "Home"), ("courses", "Courses"), ("today", "Today")]:
            b = ctk.CTkButton(
                side, text=label, anchor="w", fg_color="transparent", text_color=theme.TEXT,
                hover_color=theme.BG, command=lambda k=key: self.show(k),
            )
            b.pack(fill="x", padx=8, pady=6)
            self.nav[key] = b

        self.show("home")

    def show(self, name: str):
        for f in self.frames.values():
            f.pack_forget()
        self.frames[name].pack(fill="both", expand=True)
        for k, b in self.nav.items():
            if k == name:
                b.configure(fg_color=theme.BG, text_color=theme.GREEN)
            else:
                b.configure(fg_color="transparent", text_color=theme.TEXT)
        self._refresh()

    def _refresh(self):
        cid = db.get_active_course_id()
        if cid:
            c = db.get_course(cid)
            if c:
                self.course_lbl.configure(text=c["name"])
            else:
                self.course_lbl.configure(text="No course")
        else:
            self.course_lbl.configure(text="No course")
        for f in self.frames.values():
            if hasattr(f, "refresh"):
                f.refresh()


def main():
    DuonoApp().mainloop()


if __name__ == "__main__":
    main()
