"""Reusable Duolingo-style UI pieces."""
import customtkinter as ctk

import theme


def pill_button(parent, text, command=None, color=theme.GREEN, width=200, height=theme.BTN_HEIGHT):
    btn = ctk.CTkButton(
        parent,
        text=text,
        command=command,
        fg_color=color,
        hover_color=theme.GREEN_SHADOW if color == theme.GREEN else color,
        text_color=theme.WHITE,
        font=theme.FONT_BTN,
        corner_radius=24,
        height=height,
        width=width,
    )
    return btn


def card(parent, **kwargs):
    return ctk.CTkFrame(
        parent,
        fg_color=theme.WHITE,
        corner_radius=theme.RADIUS,
        border_width=1,
        border_color=theme.BORDER,
        **kwargs,
    )


def section_banner(parent, title: str, subtitle: str, color=theme.TEAL):
    frame = ctk.CTkFrame(parent, fg_color=color, corner_radius=theme.RADIUS)
    ctk.CTkLabel(frame, text=title, font=theme.FONT_TITLE, text_color=theme.WHITE).pack(
        anchor="w", padx=16, pady=(12, 0)
    )
    ctk.CTkLabel(frame, text=subtitle, font=theme.FONT_SMALL, text_color=theme.WHITE).pack(
        anchor="w", padx=16, pady=(0, 12)
    )
    return frame


def success_bar(parent, message: str, on_continue):
    overlay = ctk.CTkFrame(parent, fg_color=theme.GREEN, corner_radius=0)
    ctk.CTkLabel(overlay, text=f"✓  {message}", font=theme.FONT_BTN, text_color=theme.WHITE).pack(
        side="left", padx=20, pady=16
    )
    pill_button(overlay, "CONTINUE", on_continue, width=140, height=36).pack(side="right", padx=16, pady=10)
    return overlay
