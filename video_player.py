"""In-app video player (VLC embed for local/cached files)."""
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


def _vlc_available() -> bool:
    if sys.platform == "darwin":
        return os.path.isdir("/Applications/VLC.app")
    return bool(_vlc_path())


def _vlc_path() -> str | None:
    if sys.platform == "darwin":
        p = "/Applications/VLC.app/Contents/MacOS"
        if os.path.isdir(p):
            os.environ.setdefault("VLC_PLUGIN_PATH", os.path.join(p, "plugins"))
        if os.path.isfile("/Applications/VLC.app/Contents/MacOS/VLC"):
            return "/Applications/VLC.app/Contents/MacOS/VLC"
    if sys.platform == "win32":
        for p in (
            r"C:\Program Files\VideoLAN\VLC\vlc.exe",
            r"C:\Program Files (x86)\VideoLAN\VLC\vlc.exe",
        ):
            if os.path.isfile(p):
                return p
    if sys.platform.startswith("linux"):
        for p in ("/usr/bin/vlc", "/usr/local/bin/vlc"):
            if os.path.isfile(p):
                return p
    return None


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
    """Play video inside this frame using VLC."""

    def __init__(self, master, height=320, **kwargs):
        super().__init__(master, height=height, fg_color="#000000", corner_radius=8, **kwargs)
        self.pack_propagate(False)

        self._current_url: str | None = None
        self._local_path: str | None = None
        self._busy = False
        self._embed_ok = False

        self._host = tk.Frame(self, bg="black", highlightthickness=0)
        self._host.pack(fill="both", expand=True, padx=2, pady=2)

        self._status = ctk.CTkLabel(
            self, text="", font=theme.FONT_SMALL, text_color="#888888", height=0
        )

        bar = ctk.CTkFrame(self, fg_color="transparent", height=44)
        bar.pack(fill="x", padx=8, pady=(0, 6))
        self._play_btn = ctk.CTkButton(
            bar, text="▶ Play", width=90, height=32, fg_color=theme.GREEN,
            command=self._on_play,
        )
        self._play_btn.pack(side="left", padx=4)
        ctk.CTkButton(
            bar, text="⏸ Pause", width=90, height=32, fg_color=theme.BORDER,
            text_color=theme.TEXT, command=self._on_pause,
        ).pack(side="left", padx=4)

        self._vlc_instance = None
        self._vlc_player = None

    def stop(self):
        if self._vlc_player:
            try:
                self._vlc_player.stop()
            except Exception:
                pass
        self._current_url = None
        self._local_path = None
        self._busy = False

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
        if not _vlc_available():
            self._show_overlay("Install VLC from videolan.org")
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
            self.after(0, lambda: self._play_embedded(path))
        except Exception as e:
            self.after(0, lambda: self._on_fail(str(e)))

    def _init_vlc(self) -> bool:
        if self._vlc_player:
            return True
        try:
            import vlc

            self._vlc_instance = vlc.Instance("--quiet", "--no-video-title-show")
            self._vlc_player = self._vlc_instance.media_player_new()
            return True
        except Exception:
            return False

    def _play_embedded(self, path: str):
        self._hide_overlay()
        if not self._init_vlc():
            self._open_external_only(path)
            return
        try:
            for w in self._host.winfo_children():
                w.destroy()
            surface = tk.Frame(self._host, bg="black")
            surface.pack(fill="both", expand=True)
            self._host.update_idletasks()
            self.update_idletasks()

            media = self._vlc_instance.media_new(path)
            self._vlc_player.set_media(media)
            wid = surface.winfo_id()
            if sys.platform == "darwin":
                self._vlc_player.set_nsobject(wid)
            elif sys.platform.startswith("linux"):
                self._vlc_player.set_xwindow(wid)
            elif sys.platform == "win32":
                self._vlc_player.set_hwnd(wid)
            self._vlc_player.play()
            self._embed_ok = True
            self._busy = False
            self._play_btn.configure(state="normal", text="▶ Play")
            if sys.platform == "darwin":
                self.after(300, self._mac_rebind, surface)
        except Exception as e:
            self._embed_ok = False
            self._open_external_only(path, extra=str(e))

    def _mac_rebind(self, surface: tk.Frame):
        if self._vlc_player and surface.winfo_exists():
            try:
                self._vlc_player.set_nsobject(surface.winfo_id())
            except Exception:
                pass

    def _open_external_only(self, path: str, extra: str = ""):
        """Fallback if embed fails — one file only (avoids stream errors)."""
        self._busy = False
        self._play_btn.configure(state="normal", text="▶ Play")
        try:
            if sys.platform == "darwin":
                subprocess.run(["open", "-a", "VLC", path], check=True, timeout=30)
            else:
                vlc = _vlc_path()
                if vlc:
                    subprocess.Popen([vlc, "--play-and-exit", path])
            self._show_overlay("Opened in VLC window\n(embed failed on this Mac)")
        except Exception as e:
            self._show_overlay(f"Could not play.\n{e}"[:100])

    def _on_pause(self):
        if self._vlc_player:
            try:
                self._vlc_player.pause()
            except Exception:
                pass

    def _on_fail(self, msg: str):
        self._busy = False
        self._play_btn.configure(state="normal", text="▶ Play")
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
