# -*- coding: utf-8 -*-
"""공통 UI 컴포넌트 라이브러리 (components.py)
- 디자인 시스템: JARVIS Cyber-Glassmorphism (아이언맨 자비스 + 애플 비전OS 퓨전 3D 테마)
- 3D 입체 글래스 카드, 네온 발광 버튼, 홀로그래픽 KPI 타일, HUD 토스트
"""
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional, List, Any
from .design_tokens import Colors, Fonts, Spacing


class CardFrame(tk.Frame):
    """3D 입체 다크 크리스탈 글래스 카드 (네온 엣지 + 입체 베벨 효과)"""
    def __init__(self, parent, bg: str = Colors.CARD_BG, border_color: str = Colors.BORDER, padx: int = 16, pady: int = 16, **kwargs):
        super().__init__(parent, bg=border_color, padx=1, pady=1, **kwargs)
        self.inner = tk.Frame(self, bg=bg, padx=padx, pady=pady)
        self.inner.pack(fill="both", expand=True)

    def get_container(self) -> tk.Frame:
        return self.inner


class PrimaryButton(tk.Button):
    """자비스 아크 리액터 네온 시안 버튼 (핵심 액션 전용)"""
    def __init__(self, parent, text: str, command: Optional[Callable] = None, **kwargs):
        super().__init__(
            parent,
            text=text,
            command=command,
            font=Fonts.SUBTITLE,
            bg="#00F0FF",
            fg="#050811",              # 다크 텍스트로 가독성 극대화
            activebackground="#38BDF8",
            activeforeground="#050811",
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=18,
            pady=8,
            **kwargs
        )
        self.bind("<Enter>", lambda e: self._on_enter())
        self.bind("<Leave>", lambda e: self._on_leave())

    def _on_enter(self):
        if str(self["state"]) != "disabled":
            self.configure(bg="#38BDF8")

    def _on_leave(self):
        if str(self["state"]) != "disabled":
            self.configure(bg="#00F0FF")


class SecondaryButton(tk.Button):
    """애플 글래스 & 네온 엣지 서브 액션 버튼"""
    def __init__(self, parent, text: str, command: Optional[Callable] = None, **kwargs):
        super().__init__(
            parent,
            text=text,
            command=command,
            font=Fonts.CAPTION_BOLD,
            bg="#0D182E",
            fg="#38BDF8",
            activebackground="#132342",
            activeforeground="#00F0FF",
            relief="solid",
            bd=1,
            highlightbackground="#1E355B",
            highlightcolor="#00F0FF",
            highlightthickness=1,
            cursor="hand2",
            padx=14,
            pady=6,
            **kwargs
        )
        self.bind("<Enter>", lambda e: self._on_enter())
        self.bind("<Leave>", lambda e: self._on_leave())

    def _on_enter(self):
        if str(self["state"]) != "disabled":
            self.configure(bg="#1A2E56", fg="#00F0FF", highlightbackground="#00F0FF")

    def _on_leave(self):
        if str(self["state"]) != "disabled":
            self.configure(bg="#0D182E", fg="#38BDF8", highlightbackground="#1E355B")


class GhostButton(tk.Button):
    """사이버틱 고스트 버튼 (투명 글래스)"""
    def __init__(self, parent, text: str, command: Optional[Callable] = None, fg: str = Colors.TEXT_MUTED, **kwargs):
        super().__init__(
            parent,
            text=text,
            command=command,
            font=Fonts.CAPTION,
            bg=Colors.BG,
            fg=fg,
            activebackground=Colors.CARD_BG,
            activeforeground=Colors.TEXT,
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=10,
            pady=4,
            **kwargs
        )
        self.bind("<Enter>", lambda e: self.configure(bg=Colors.CARD_BG, fg=Colors.PRIMARY))
        self.bind("<Leave>", lambda e: self.configure(bg=Colors.BG, fg=fg))


class KpiCard(tk.Frame):
    """3D 홀로그래픽 KPI 타일 컴포넌트"""
    def __init__(self, parent, title: str, count: int = 0, unit: str = "건", on_click: Optional[Callable] = None):
        super().__init__(parent, bg=Colors.BORDER, padx=1, pady=1, cursor="hand2" if on_click else "")
        self.count = count
        self.on_click = on_click

        self.inner = tk.Frame(self, bg=Colors.CARD_BG, padx=14, pady=10)
        self.inner.pack(fill="both", expand=True)

        self.lbl_title = tk.Label(self.inner, text=title, font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG)
        self.lbl_title.pack(anchor="w")

        val_frame = tk.Frame(self.inner, bg=Colors.CARD_BG)
        val_frame.pack(anchor="w", pady=(2, 0))

        count_color = Colors.PRIMARY if count > 0 else Colors.TEXT_MUTED
        self.lbl_count = tk.Label(val_frame, text=str(count), font=(Fonts.FAMILY, 16, "bold"), fg=count_color, bg=Colors.CARD_BG)
        self.lbl_count.pack(side="left")

        self.lbl_unit = tk.Label(val_frame, text=f" {unit}", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG)
        self.lbl_unit.pack(side="left", pady=(4, 0))

        if on_click:
            for w in [self, self.inner, self.lbl_title, self.lbl_count, self.lbl_unit, val_frame]:
                w.bind("<Button-1>", lambda e: on_click())
                w.bind("<Enter>", lambda e: (self.configure(bg=Colors.PRIMARY), self.inner.configure(bg=Colors.CARD_HOVER)))
                w.bind("<Leave>", lambda e: (self.configure(bg=Colors.BORDER), self.inner.configure(bg=Colors.CARD_BG)))

    def update_count(self, new_count: int):
        self.count = new_count
        count_color = Colors.PRIMARY if new_count > 0 else Colors.TEXT_MUTED
        self.lbl_count.configure(text=str(new_count), fg=count_color)


class ToastNotification:
    """우측 하단/상단 플로팅 사이버 HUD 알림창"""
    _current_toast = None

    @classmethod
    def show(cls, master: tk.Tk, message: str, kind: str = "success"):
        if cls._current_toast and cls._current_toast.winfo_exists():
            cls._current_toast.destroy()

        border_c = Colors.SUCCESS if kind == "success" else (Colors.DANGER if kind == "danger" else Colors.PRIMARY)
        bg_color = "#0B1528"
        fg_color = Colors.TEXT

        toast = tk.Toplevel(master)
        cls._current_toast = toast
        toast.overrideredirect(True)
        toast.attributes("-topmost", True)

        border_frame = tk.Frame(toast, bg=border_c, padx=1, pady=1)
        border_frame.pack()

        frame = tk.Frame(border_frame, bg=bg_color, padx=18, pady=10)
        frame.pack()

        prefix = "⚡  " if kind == "success" else ("⚠️  " if kind == "danger" else "ℹ  ")
        lbl = tk.Label(frame, text=f"{prefix}{message}", font=Fonts.SUBTITLE, fg=fg_color, bg=bg_color)
        lbl.pack()

        toast.update_idletasks()
        w = toast.winfo_width()
        h = toast.winfo_height()

        mx = master.winfo_rootx()
        my = master.winfo_rooty()
        mw = master.winfo_width()
        mh = master.winfo_height()

        x = mx + mw - w - 24
        y = my + mh - h - 24
        toast.geometry(f"+{max(0, x)}+{max(0, y)}")

        toast.after(2600, lambda: toast.destroy() if toast.winfo_exists() else None)


class EmptyState(tk.Frame):
    """사이버틱 홀로그램 대기 상태 뷰"""
    def __init__(self, parent, title: str, description: str, action_text: Optional[str] = None, on_action: Optional[Callable] = None):
        super().__init__(parent, bg=Colors.CARD_BG, padx=24, pady=32)
        
        lbl_icon = tk.Label(self, text="⌬", font=(Fonts.FAMILY, 28, "bold"), fg=Colors.PRIMARY, bg=Colors.CARD_BG)
        lbl_icon.pack(pady=(0, 6))

        lbl_title = tk.Label(self, text=title, font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG)
        lbl_title.pack(pady=(0, 4))

        lbl_desc = tk.Label(self, text=description, font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG, justify="center")
        lbl_desc.pack(pady=(0, 14))

        if action_text and on_action:
            btn = SecondaryButton(self, text=action_text, command=on_action)
            btn.pack()


class ChipGroup(tk.Frame):
    """단일 선택 사이버 칩 그룹 컴포넌트"""
    def __init__(self, parent, options: List[str], initial_selection: int = 0, on_change: Optional[Callable[[str], None]] = None):
        super().__init__(parent, bg=Colors.CARD_BG)
        self.options = options
        self.selected_idx = initial_selection
        self.on_change = on_change
        self.buttons: List[tk.Button] = []

        for idx, opt in enumerate(options):
            btn = tk.Button(
                self,
                text=opt,
                font=Fonts.CAPTION_BOLD,
                relief="flat",
                bd=0,
                cursor="hand2",
                padx=14,
                pady=5,
                command=lambda i=idx: self.select(i),
            )
            btn.pack(side="left", padx=(0, 6))
            self.buttons.append(btn)

        self._render_state()

    def select(self, index: int):
        self.selected_idx = index
        self._render_state()
        if self.on_change:
            self.on_change(self.options[index])

    def get_selected(self) -> str:
        return self.options[self.selected_idx]

    def _render_state(self):
        for idx, btn in enumerate(self.buttons):
            if idx == self.selected_idx:
                btn.configure(bg=Colors.PRIMARY, fg="#050811")
            else:
                btn.configure(bg=Colors.CHIP_BG, fg=Colors.TEXT_MUTED)
