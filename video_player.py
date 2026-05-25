"""In-app video player using subprocess."""
import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path

import customtkinter as ctk

import theme

CACHE_DIR = Path(__file__).parent / "video_cache"


def _is_youtube(url: str) -> bool:
    low = url.lower()
    return "youtube.com" in low or "youtu.be" in low


def _download_youtube(page_url: str) -> str:
    try:
        import certifi
        os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    except ImportError:
        pass
    import yt_dlp

    CACHE_DIR.mkdir(exist_ok=True)
    opts = {
        "quiet": True,
        "no_warnings": True,
        "format": "best[height<=720][ext=mp4]/best[ext=mp4]/best",
        "outtmpl": str(CACHE_DIR / "%(id)s.%(ext)s"),
        "overwrites": False,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(page_url, download=True)
        path = ydl.prepare_filename(info)
    if os.path.isfile(path):
        return path
    base = Path(path).stem
    for f in CACHE_DIR.glob(f"{base}.*"):
        if f.is_file():
            return str(f)
    raise RuntimeError("Download finished but file not found.")


def _resolve_to_local(url_or_path: str) -> str:
    if os.path.isfile(url_or_path):
        return url_or_path
    if _is_youtube(url_or_path):
        return _download_youtube(url_or_path)
    raise RuntimeError("Only YouTube links and local video files are supported.")


class EmbeddedPlayer(ctk.CTkFrame):
    """Play video using available system player."""

    def __init__(self, master, height=320, **kwargs):
        super().__init__(master, height=height, fg_color="#000000", corner_radius=8, **kwargs)
        self.pack_propagate(False)

        self._current_url: str | None = None
        self._local_path: str | None = None
        self._busy = False
        self._player_process = None

        self._host = tk.Frame(self, bg="black", highlightthickness=0)
        self._host.pack(fill="both", expand=True, padx=2, pady=2)

        bar = ctk.CTkFrame(self, fg_color="transparent", height=44)
        bar.pack(fill="x", padx=8, pady=(0, 6))
        self._play_btn = ctk.CTkButton(
            bar, text="▶ Play", width=90, height=32, fg_color=theme.GREEN,
            command=self._on_play,
        )
        self._play_btn.pack(side="left", padx=4)
        self._pause_btn = ctk.CTkButton(
            bar, text="⏸ Pause", width=90, height=32, fg_color=theme.BORDER,
            text_color=theme.TEXT, command=self._on_pause, state="disabled",
        )
        self._pause_btn.pack(side="left", padx=4)

    def stop(self):
        if self._player_process:
            try:
                self._player_process.terminate()
            except Exception:
                pass
            self._player_process = None
        self._current_url = None
        self._local_path = None
        self._busy = False
        self._pause_btn.configure(state="disabled")

    def load(self, url_or_path: str | None):
        """Prepare video; does not auto-play (click Play)."""
        self.stop()
        if not url_or_path or not str(url_or_path).strip():
            return
        self._current_url = str(url_or_path).strip()
        if _is_youtube(self._current_url) and "v=" in self._current_url:
            vid = self._current_url.split("v=")[-1].split("&")[0]
            if len(vid) < 11:
                self._show_overlay("Fix the full YouTube URL in Courses → Edit")
                return

    def _on_play(self):
        if self._busy:
            return
        if not self._current_url:
            return
        
        self._busy = True
        self._play_btn.configure(state="disabled", text="…")
        self._show_overlay("Loading…")
        threading.Thread(target=self._prepare_and_play, daemon=True).start()

    def _prepare_and_play(self):
        try:
            if self._local_path and os.path.isfile(self._local_path):
                path = self._local_path
            else:
                path = _resolve_to_local(self._current_url)
                self._local_path = path
            self.after(0, lambda: self._play_video(path))
        except Exception as e:
            self.after(0, lambda: self._on_fail(str(e)))

    def _play_video(self, path: str):
        """Play video using best available player."""
        self._hide_overlay()
        self._busy = False
        self._play_btn.configure(state="normal", text="▶ Play")
        self._pause_btn.configure(state="normal")
        
        played = False
        
        # Try mpv first (check both /Applications and PATH)
        if not played:
            try:
                mpv_path = "/Applications/mpv.app/Contents/MacOS/mpv"
                if os.path.isfile(mpv_path):
                    self._player_process = subprocess.Popen(
                        [mpv_path, path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                    self._show_overlay("Playing with mpv…")
                    played = True
                else:
                    # Try from PATH
                    self._player_process = subprocess.Popen(
                        ["mpv", path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                    self._show_overlay("Playing with mpv…")
                    played = True
            except FileNotFoundError:
                pass
        
        # Try VLC
        if not played:
            try:
                if sys.platform == "darwin":
                    subprocess.Popen(["open", "-a", "VLC", path])
                    self._show_overlay("Playing in VLC…")
                    played = True
                elif sys.platform == "win32":
                    for vlc_path in [
                        r"C:\Program Files\VideoLAN\VLC\vlc.exe",
                        r"C:\Program Files (x86)\VideoLAN\VLC\vlc.exe",
                    ]:
                        if os.path.isfile(vlc_path):
                            self._player_process = subprocess.Popen([vlc_path, "--play-and-exit", path])
                            self._show_overlay("Playing in VLC…")
                            played = True
                            break
                else:
                    self._player_process = subprocess.Popen(["vlc", path])
                    self._show_overlay("Playing in VLC…")
                    played = True
            except FileNotFoundError:
                pass
        
        # Try QuickTime on macOS
        if not played and sys.platform == "darwin":
            try:
                subprocess.Popen(["open", path])
                self._show_overlay("Playing…")
                played = True
            except Exception:
                pass
        
        if not played:
            self._show_overlay("No video player found.\nInstall VLC or mpv.")

    def _on_pause(self):
        """Pause playback."""
        if self._player_process:
            try:
                self._player_process.send_signal(18)
            except Exception:
                pass

    def _on_fail(self, msg: str):
        self._busy = False
        self._play_btn.configure(state="normal", text="▶ Play")
        self._pause_btn.configure(state="disabled")
        self._show_overlay(msg[:140])

    def _show_overlay(self, text: str):
        self._hide_overlay()
        self._overlay = ctk.CTkLabel(
            self._host, text=text, font=theme.FONT_SMALL, text_color="#aaaaaa", wraplength=360
        )
        self._overlay.place(relx=0.5, rely=0.5, anchor="center")

    def _hide_overlay(self):
        if hasattr(self, "_overlay") and self._overlay.winfo_exists():
            self._overlay.destroy()
