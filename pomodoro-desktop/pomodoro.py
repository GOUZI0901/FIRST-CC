#!/usr/bin/env python3
"""
番茄钟 — Desktop Pomodoro Timer
Native Windows desktop app built with Python + tkinter
Run: python pomodoro.py
"""
import tkinter as tk
from tkinter import ttk
import math
import time
import threading
import json
import os
import sys
import winsound
from datetime import date
from pathlib import Path

# ─── Config ───────────────────────────────────────────────────
APP_NAME = "🍅 番茄钟"
DATA_FILE = Path(os.path.expanduser("~")) / ".pomodoro_data.json"

MODES = {
    "focus":       {"label": "专注",   "minutes": 25, "accent": "#d4896a", "ring": "#c4734f", "bg": "#1a1410", "surface": "#241c15", "text": "#e8d5c8", "dim": "#8a7062"},
    "short-break": {"label": "短休息", "minutes": 5,  "accent": "#6db894", "ring": "#5a9e7c", "bg": "#101714", "surface": "#18241e", "text": "#c8dfd4", "dim": "#628a74"},
    "long-break":  {"label": "长休息", "minutes": 15, "accent": "#6db894", "ring": "#5a9e7c", "bg": "#101714", "surface": "#18241e", "text": "#c8dfd4", "dim": "#628a74"},
}

CIRC_RADIUS = 130          # radius of progress ring
CIRC_WIDTH = 8             # ring stroke width
CANVAS_SIZE = 320          # canvas pixel size


# ─── Data Persistence ─────────────────────────────────────────
def load_data():
    today = date.today().isoformat()
    try:
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        if data.get("date") != today:
            return {"date": today, "sessions": 0}
        return data
    except (FileNotFoundError, json.JSONDecodeError):
        return {"date": today, "sessions": 0}

def save_data(data):
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


# ─── Audio ────────────────────────────────────────────────────
def play_beep(freq=880, dur=200):
    """Play a simple beep using winsound (non-blocking in thread)"""
    try:
        winsound.Beep(freq, dur)
    except:
        pass  # some systems don't support Beep

def play_complete_sound():
    """Three ascending beeps in a background thread"""
    def _play():
        time.sleep(0.05)
        play_beep(660, 200)
        time.sleep(0.12)
        play_beep(880, 180)
        time.sleep(0.12)
        play_beep(1100, 350)
    t = threading.Thread(target=_play, daemon=True)
    t.start()

def play_click():
    threading.Thread(target=lambda: play_beep(1400, 60), daemon=True).start()


# ─── Main Application ──────────────────────────────────────────
class PomodoroApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("400x600")
        self.root.minsize(340, 540)
        self.root.configure(bg="#1a1410")
        self.root.resizable(True, True)

        # State
        data = load_data()
        self.sessions_done = data["sessions"]
        self.mode = "focus"
        self.total_sec = MODES[self.mode]["minutes"] * 60
        self.remain_sec = self.total_sec
        self.running = False
        self.timer_id = None
        self._ring_angle = 360  # current displayed angle for smooth animation

        # Colors from current mode
        self._apply_theme()

        self._build_ui()
        self._update_display()
        self._update_dots()

        # Keyboard shortcuts
        self.root.bind("<space>", lambda e: self._toggle())
        self.root.bind("r", lambda e: self._reset())
        self.root.bind("<Right>", lambda e: self._skip())
        self.root.bind("1", lambda e: self._switch_mode("focus"))
        self.root.bind("2", lambda e: self._switch_mode("short-break"))
        self.root.bind("3", lambda e: self._switch_mode("long-break"))

        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── Theme ──────────────────────────────────────────────────
    def _apply_theme(self):
        m = MODES[self.mode]
        self.c_bg = m["bg"]
        self.c_surface = m["surface"]
        self.c_ring = m["ring"]
        self.c_accent = m["accent"]
        self.c_text = m["text"]
        self.c_dim = m["dim"]
        self.root.configure(bg=self.c_bg)

    # ── Build UI ───────────────────────────────────────────────
    def _build_ui(self):
        # Main frame
        self.main = tk.Frame(self.root, bg=self.c_bg)
        self.main.pack(fill="both", expand=True, padx=24, pady=20)

        # ── Title ──
        title_frame = tk.Frame(self.main, bg=self.c_bg)
        title_frame.pack(pady=(10, 20))
        tk.Label(title_frame, text="🍅 番茄钟", font=("Microsoft YaHei UI", 16, "bold"),
                 fg=self.c_text, bg=self.c_bg).pack()
        tk.Label(title_frame, text="Pomodoro Timer", font=("Segoe UI", 9),
                 fg=self.c_dim, bg=self.c_bg).pack()

        # ── Mode Tabs ──
        tab_frame = tk.Frame(self.main, bg=self.c_surface)
        tab_frame.pack(pady=(0, 20))
        # Make it pill-shaped with padding
        inner_tab = tk.Frame(tab_frame, bg=self.c_surface, padx=4, pady=4)
        inner_tab.pack()

        self.tab_btns = {}
        for key in ["focus", "short-break", "long-break"]:
            lbl = MODES[key]["label"]
            btn = tk.Button(inner_tab, text=lbl,
                           font=("Microsoft YaHei UI", 10),
                           fg=self.c_dim, bg=self.c_surface,
                           activebackground=self.c_surface,
                           activeforeground=self.c_text,
                           relief="flat", bd=0,
                           padx=16, pady=8,
                           cursor="hand2",
                           command=lambda k=key: self._switch_mode(k))
            btn.pack(side="left", padx=1)
            self.tab_btns[key] = btn

        self._update_tab_style()

        # ── Timer Canvas ──
        canvas_frame = tk.Frame(self.main, bg=self.c_bg)
        canvas_frame.pack(pady=(0, 20))

        self.canvas = tk.Canvas(canvas_frame, width=CANVAS_SIZE, height=CANVAS_SIZE,
                                bg=self.c_bg, highlightthickness=0)
        self.canvas.pack()

        # Center coordinates
        cx = cy = CANVAS_SIZE // 2
        r = CIRC_RADIUS

        # Background ring (track)
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                outline=self._rgba(self.c_ring, 0.12),
                                width=CIRC_WIDTH, tags="track")

        # Glow ring (subtle outer glow effect)
        self.canvas.create_oval(cx - r - 6, cy - r - 6, cx + r + 6, cy + r + 6,
                                outline=self._rgba(self.c_ring, 0.08),
                                width=18, tags="glow")

        # Progress arc (drawn as arc, updated on tick)
        # Start from top (90 degrees)
        self.progress_arc = self.canvas.create_arc(
            cx - r, cy - r, cx + r, cy + r,
            start=90, extent=-359.99,
            outline=self.c_ring, width=CIRC_WIDTH,
            style="arc", tags="progress"
        )

        # Timer text on canvas
        self.time_text = self.canvas.create_text(
            cx, cy - 8, text="25:00",
            font=("Segoe UI", 56, "normal"),
            fill=self.c_text, anchor="center"
        )
        self.label_text = self.canvas.create_text(
            cx, cy + 32, text="专注",
            font=("Microsoft YaHei UI", 10),
            fill=self.c_dim, anchor="center"
        )

        # ── Controls ──
        ctrl_frame = tk.Frame(self.main, bg=self.c_bg)
        ctrl_frame.pack(pady=(0, 12))

        # Reset button
        self.btn_reset = tk.Button(ctrl_frame, text="↺",
                                  font=("Segoe UI", 14),
                                  fg=self.c_dim, bg=self.c_surface,
                                  activebackground=self.c_surface,
                                  activeforeground=self.c_accent,
                                  relief="flat", bd=0,
                                  width=3, height=1,
                                  cursor="hand2",
                                  command=self._reset)
        self.btn_reset.pack(side="left", padx=10)

        # Play/Pause button (large)
        self.btn_play = tk.Button(ctrl_frame, text="▶",
                                  font=("Segoe UI", 20, "bold"),
                                  fg=self.c_bg, bg=self.c_accent,
                                  activebackground=self.c_accent,
                                  activeforeground=self.c_bg,
                                  relief="flat", bd=0,
                                  width=4, height=2,
                                  cursor="hand2",
                                  command=self._toggle)
        self.btn_play.pack(side="left", padx=10)

        # Skip button
        self.btn_skip = tk.Button(ctrl_frame, text="⏭",
                                  font=("Segoe UI", 14),
                                  fg=self.c_dim, bg=self.c_surface,
                                  activebackground=self.c_surface,
                                  activeforeground=self.c_accent,
                                  relief="flat", bd=0,
                                  width=3, height=1,
                                  cursor="hand2",
                                  command=self._skip)
        self.btn_skip.pack(side="left", padx=10)

        # ── Session Counter ──
        count_frame = tk.Frame(self.main, bg=self.c_bg)
        count_frame.pack(pady=(8, 0))

        tk.Label(count_frame, text="今日完成",
                font=("Microsoft YaHei UI", 9),
                fg=self.c_dim, bg=self.c_bg).pack(side="left", padx=(0, 8))

        self.dot_canvas = tk.Canvas(count_frame, width=52, height=14,
                                    bg=self.c_bg, highlightthickness=0)
        self.dot_canvas.pack(side="left", padx=(0, 8))
        self.dot_items = []
        for i in range(4):
            x = 8 + i * 13
            dot = self.dot_canvas.create_oval(x - 3, 4, x + 3, 10,
                                              fill=self._rgba(self.c_ring, 0.15),
                                              outline="")
            self.dot_items.append(dot)

        self.count_label = tk.Label(count_frame, text="0",
                                   font=("Segoe UI", 11, "bold"),
                                   fg=self.c_text, bg=self.c_bg, width=3, anchor="w")
        self.count_label.pack(side="left")

        # ── Footer ──
        tk.Label(self.main, text="空格 开始/暂停 · R 重置 · → 跳过 · 1/2/3 切换模式",
                font=("Microsoft YaHei UI", 7),
                fg=self._rgba(self.c_dim, 0.4), bg=self.c_bg).pack(side="bottom", pady=(4, 0))

    # ── Helpers ────────────────────────────────────────────────
    def _rgba(self, hex_color, alpha):
        """Convert hex color to tkinter-compatible rgba string (for canvas items)"""
        hex_color = hex_color.lstrip("#")
        r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
        # tkinter canvas doesn't support alpha directly;
        # we blend with background and return hex
        br, bg_, bb = (int(self.c_bg[1:3], 16), int(self.c_bg[3:5], 16), int(self.c_bg[5:7], 16))
        r = int(r * alpha + br * (1 - alpha))
        g = int(g * alpha + bg_ * (1 - alpha))
        b = int(b * alpha + bb * (1 - alpha))
        return f"#{r:02x}{g:02x}{b:02x}"

    # ── Update UI ──────────────────────────────────────────────
    def _update_tab_style(self):
        for key, btn in self.tab_btns.items():
            if key == self.mode:
                btn.configure(bg=self.c_accent, fg=self.c_bg,
                             activebackground=self.c_accent, activeforeground=self.c_bg)
            else:
                btn.configure(bg=self.c_surface, fg=self.c_dim,
                             activebackground=self.c_surface, activeforeground=self.c_text)

    def _format_time(self, sec):
        m, s = divmod(sec, 60)
        return f"{m:02d}:{s:02d}"

    def _angle_for(self, sec):
        """Convert remaining seconds to progress angle (0 = full, 360 = empty)"""
        if self.total_sec == 0:
            return 0
        return 360 * (1 - sec / self.total_sec)

    def _update_ring(self):
        """Animate the progress ring to current remain_sec"""
        target_angle = self._angle_for(self.remain_sec)
        # Smooth transition: move 20% toward target each call
        diff = target_angle - self._ring_angle
        if abs(diff) < 0.5:
            self._ring_angle = target_angle
        else:
            self._ring_angle += diff * 0.35

        extent = -359.99 + self._ring_angle
        self.canvas.itemconfigure(self.progress_arc, start=90, extent=extent,
                                  outline=self.c_ring)

    def _update_display(self):
        self.canvas.itemconfigure(self.time_text, text=self._format_time(self.remain_sec),
                                  fill=self.c_text)
        self.canvas.itemconfigure(self.label_text, text=MODES[self.mode]["label"],
                                  fill=self.c_dim)
        self._update_ring()

    def _update_dots(self):
        active_color = self.c_accent
        dim_color = self._rgba(self.c_ring, 0.15)
        for i, dot_id in enumerate(self.dot_items):
            fill = active_color if i < (self.sessions_done % 4) else dim_color
            self.dot_canvas.itemconfigure(dot_id, fill=fill)
        self.count_label.configure(text=str(self.sessions_done), fg=self.c_text)

    def _refresh_all_colors(self):
        """Refresh all UI elements after a theme change"""
        self._apply_theme()
        self.main.configure(bg=self.c_bg)
        self.canvas.configure(bg=self.c_bg)
        self.dot_canvas.configure(bg=self.c_bg)
        self.root.configure(bg=self.c_bg)

        cx = CANVAS_SIZE // 2
        r = CIRC_RADIUS
        self.canvas.itemconfigure("track", outline=self._rgba(self.c_ring, 0.12))
        self.canvas.itemconfigure("glow", outline=self._rgba(self.c_ring, 0.08))
        self.canvas.itemconfigure(self.progress_arc, outline=self.c_ring)
        self.canvas.itemconfigure(self.label_text, fill=self.c_dim)

        # Update buttons
        self.btn_reset.configure(bg=self.c_surface, fg=self.c_dim,
                                activebackground=self.c_surface, activeforeground=self.c_accent)
        self.btn_skip.configure(bg=self.c_surface, fg=self.c_dim,
                               activebackground=self.c_surface, activeforeground=self.c_accent)
        self.btn_play.configure(bg=self.c_accent, fg=self.c_bg,
                               activebackground=self.c_accent, activeforeground=self.c_bg)
        self.count_label.configure(fg=self.c_text)

        # Update all labels
        for widget in self.main.winfo_children():
            self._recolor_widget(widget)

        self._update_tab_style()
        self._update_dots()

    def _recolor_widget(self, widget):
        """Recursively update colors of a widget tree"""
        try:
            if isinstance(widget, tk.Label):
                current_fg = widget.cget("fg")
                widget.configure(bg=self.c_bg)
                if current_fg != self.c_accent and current_fg != self.c_bg:
                    if widget.cget("font") and "7" in str(widget.cget("font")):
                        widget.configure(fg=self._rgba(self.c_dim, 0.4))
                    else:
                        widget.configure(fg=self.c_text if widget.cget("font") and "16" in str(widget.cget("font")) else self.c_dim)
            elif isinstance(widget, tk.Frame):
                widget.configure(bg=self.c_bg if widget != self.main else self.c_bg)
            for child in widget.winfo_children():
                self._recolor_widget(child)
        except:
            pass

    def _update_title(self):
        state = "▶" if not self.running else "⏸"
        self.root.title(f"{state} {self._format_time(self.remain_sec)} — {MODES[self.mode]['label']} — {APP_NAME}")

    # ── Timer Logic ────────────────────────────────────────────
    def _start(self):
        if self.running:
            return
        self.running = True
        self.btn_play.configure(text="⏸")
        self._update_title()
        self._tick()

    def _pause(self):
        if not self.running:
            return
        self.running = False
        if self.timer_id:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None
        self.btn_play.configure(text="▶")
        self._update_title()

    def _toggle(self):
        play_click()
        if self.running:
            self._pause()
        else:
            self._start()

    def _reset(self):
        play_click()
        self._pause()
        self.remain_sec = self.total_sec
        self._ring_angle = self._angle_for(self.remain_sec)
        self._update_display()
        self._update_title()

    def _skip(self):
        play_click()
        self._pause()
        self.remain_sec = 0
        self._ring_angle = 360
        self._update_display()
        self._update_title()
        self._on_complete()

    def _switch_mode(self, mode_key):
        play_click()
        self._pause()
        self.mode = mode_key
        self.total_sec = MODES[mode_key]["minutes"] * 60
        self.remain_sec = self.total_sec
        self._ring_angle = 0
        self._refresh_all_colors()
        self._update_display()
        self._update_title()

    def _tick(self):
        if not self.running:
            return

        if self.remain_sec <= 0:
            self._pause()
            self._on_complete()
            return

        self.remain_sec -= 1
        self._update_display()
        self._update_title()

        # Schedule next tick
        self.timer_id = self.root.after(1000, self._tick)

    def _on_complete(self):
        """Called when timer reaches 0"""
        if self.mode == "focus":
            self.sessions_done += 1
            self._save()
            self._update_dots()

        self._update_display()
        self._update_title()
        play_complete_sound()

        # Show Windows notification via taskbar flash
        try:
            self.root.attributes("-topmost", True)
            self.root.attributes("-topmost", False)
        except:
            pass

        # Flash window
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
        except:
            pass

    # ── Data ───────────────────────────────────────────────────
    def _save(self):
        save_data({"date": date.today().isoformat(), "sessions": self.sessions_done})

    def _on_close(self):
        self._pause()
        self._save()
        self.root.destroy()


# ─── Entry Point ───────────────────────────────────────────────
def main():
    root = tk.Tk()

    # Center window on screen
    root.update_idletasks()
    w, h = 400, 620
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    x = sw - w - 40  # right side of screen
    y = (sh - h) // 2
    root.geometry(f"{w}x{h}+{x}+{y}")

    app = PomodoroApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
