# -*- coding: utf-8 -*-
"""모두의 대시보드 - 사이버틱 3D 교실 도구 팝업 다이얼로그 (modu_dialogs.py)
- 컨셉: 아이언맨 자비스(JARVIS) HUD & 애플 비전OS 글래스모피즘
1. 3D 홀로그램 자리 배치도 (4분단 x 6줄 캡슐 좌석)
2. 퀀텀 룰렛 발표자 추첨기 (아크 리액터 애니메이션)
3. HUD 사이버 카운트다운 타이머 (빔프로젝터 고대비 다크 네온)
4. 비주얼 홀로그램 활동기호 모달
"""

import math
import random
import time
import tkinter as tk
from tkinter import messagebox, ttk
from typing import List, Optional

from .design_tokens import Colors, Fonts


# =========================================================================
# 1. 3D 홀로그램 자리 배치도 다이얼로그
# =========================================================================
class ModuSeatArrangerDialog(tk.Toplevel):
    """자비스 HUD 감성의 3D 홀로그램 좌석 캡슐 배치도"""

    def __init__(self, parent, student_names: Optional[List[str]] = None):
        super().__init__(parent)
        self.title("⌬ 모두의 대시보드 - 3D 홀로그램 좌석 캡슐 사령관")
        self.geometry("900x720")
        self.minsize(800, 600)
        self.configure(bg=Colors.BG_VOID)
        self.transient(parent)

        if not student_names or len(student_names) == 0:
            self.students = [f"요원 {i+1:02d}" for i in range(24)]
        else:
            self.students = list(student_names)

        self.cols = 4  # 4분단
        self.rows = max(6, math.ceil(len(self.students) / self.cols))
        self.total_seats = self.cols * self.rows
        self.current_arrangement = list(self.students) + ["(공석)"] * (self.total_seats - len(self.students))

        self._build_ui()
        self._render_seats()

    def _build_ui(self):
        # 상단 HUD 툴바
        top_bar = tk.Frame(self, bg="#0A1326", padx=24, pady=14, highlightbackground=Colors.BORDER, highlightthickness=1)
        top_bar.pack(fill="x", side="top")

        left_info = tk.Frame(top_bar, bg="#0A1326")
        left_info.pack(side="left")

        lbl_title = tk.Label(left_info, text="⌬ 3D 홀로그램 좌석 매트릭스", font=Fonts.TITLE_PAGE, fg=Colors.PRIMARY, bg="#0A1326")
        lbl_title.pack(side="left")

        lbl_sub = tk.Label(left_info, text=f"  [ 정예 요원 {len(self.students)}명 / {self.cols}분단 {self.rows}열 ]", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg="#0A1326")
        lbl_sub.pack(side="left", padx=8)

        btn_close = tk.Button(top_bar, text="✕ 닫기", font=Fonts.CAPTION, bg="#111E38", fg=Colors.TEXT_MUTED, bd=0, padx=14, pady=6, cursor="hand2", command=self.destroy)
        btn_close.pack(side="right", padx=(8, 0))

        btn_copy = tk.Button(top_bar, text="📋 클립보드 복사", font=Fonts.CAPTION_BOLD, bg="#0E2748", fg=Colors.ACCENT_GLOW, bd=0, padx=14, pady=6, cursor="hand2", command=self._copy_to_clipboard)
        btn_copy.pack(side="right", padx=4)

        btn_shuffle = tk.Button(top_bar, text="⚡ 퀀텀 자리 재배치", font=Fonts.BUTTON, bg=Colors.PRIMARY, fg="#050811", bd=0, padx=18, pady=6, cursor="hand2", command=self._shuffle_seats)
        btn_shuffle.pack(side="right", padx=4)

        # 칠판 / 교탁 홀로그램 전선
        board_frame = tk.Frame(self, bg="#0F1C36", pady=8, highlightbackground=Colors.PRIMARY, highlightthickness=1)
        board_frame.pack(fill="x", padx=24, pady=(14, 8))
        tk.Label(board_frame, text="━━━━━  FRONT SCREEN & COMMAND DESK (칠판 / 교탁)  ━━━━━", font=Fonts.SUBTITLE, fg=Colors.PRIMARY, bg="#0F1C36").pack()

        # 좌석 그리드 캔버스
        self.seats_container = tk.Frame(self, bg=Colors.BG_VOID, padx=24, pady=10)
        self.seats_container.pack(fill="both", expand=True)

        # 하단 상태 바
        bot_bar = tk.Frame(self, bg=Colors.BG_VOID, pady=8)
        bot_bar.pack(fill="x", side="bottom")
        tk.Label(bot_bar, text="⚡ JARVIS MATRIX SYSTEM · 퀀텀 난수 알고리즘으로 자리 무작위 배치 및 클립보드 내보내기를 지원합니다.", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.BG_VOID).pack()

    def _render_seats(self):
        for widget in self.seats_container.winfo_children():
            widget.destroy()

        for c in range(self.cols):
            self.seats_container.columnconfigure(c, weight=1)
        for r in range(self.rows):
            self.seats_container.rowconfigure(r, weight=1)

        idx = 0
        for r in range(self.rows):
            for c in range(self.cols):
                name = self.current_arrangement[idx] if idx < len(self.current_arrangement) else "(공석)"
                is_empty = (name == "(공석)")

                box_bg = "#0B152B" if not is_empty else "#060B16"
                border_c = Colors.BORDER_CYAN if not is_empty else "#15243F"
                text_c = "#FFFFFF" if not is_empty else "#475569"

                seat_box = tk.Frame(self.seats_container, bg=box_bg, highlightbackground=border_c, highlightthickness=1, padx=10, pady=10)
                seat_box.grid(row=r, column=c, padx=8, pady=6, sticky="nsew")

                tk.Label(seat_box, text=f"SECTOR {c+1}-{r+1}", font=Fonts.TINY, fg=Colors.TEXT_MUTED if is_empty else Colors.PRIMARY, bg=box_bg).pack(anchor="w")
                lbl_name = tk.Label(seat_box, text=name, font=Fonts.TITLE_CARD, fg=text_c, bg=box_bg)
                lbl_name.pack(pady=4)

                idx += 1

    def _shuffle_seats(self):
        shuffled = list(self.students)
        random.shuffle(shuffled)
        self.current_arrangement = shuffled + ["(공석)"] * (self.total_seats - len(shuffled))
        self._render_seats()

    def _copy_to_clipboard(self):
        lines = ["[모두의 대시보드 - 홀로그램 자리배치]", "==== (칠판 / 교탁) ===="]
        idx = 0
        for r in range(self.rows):
            row_names = []
            for c in range(self.cols):
                row_names.append(self.current_arrangement[idx])
                idx += 1
            lines.append(" | ".join(row_names))
        text = "\n".join(lines)
        self.clipboard_clear()
        self.clipboard_append(text)
        messagebox.showinfo("복사 완료", "자리 배치도 데이터가 클립보드에 복사되었습니다.\n원하는 곳에 바로 붙여넣기(Ctrl+V) 하세요.")


# =========================================================================
# 2. 퀀텀 룰렛 발표자 추첨기 다이얼로그 (아크 리액터 애니메이션)
# =========================================================================
class ModuRandomPickerDialog(tk.Toplevel):
    """자비스 아크 리액터 감성의 퀀텀 룰렛 추첨기"""

    def __init__(self, parent, student_names: Optional[List[str]] = None):
        super().__init__(parent)
        self.title("⌬ 모두의 대시보드 - 퀀텀 룰렛 발표자 추첨기")
        self.geometry("580x560")
        self.minsize(500, 480)
        self.configure(bg=Colors.BG_VOID)
        self.transient(parent)

        if not student_names or len(student_names) == 0:
            self.students = [f"학생 {i+1}" for i in range(24)]
        else:
            self.students = list(student_names)

        self.picked_history: List[str] = []
        self.is_rolling = False

        self._build_ui()

    def _build_ui(self):
        top_bar = tk.Frame(self, bg="#0A1326", padx=20, pady=14, highlightbackground=Colors.BORDER, highlightthickness=1)
        top_bar.pack(fill="x")

        tk.Label(top_bar, text="⌬ 퀀텀 룰렛 발표자 추첨기", font=Fonts.TITLE_PAGE, fg=Colors.PRIMARY, bg="#0A1326").pack(side="left")

        opt_frame = tk.Frame(top_bar, bg="#0A1326")
        opt_frame.pack(side="right")
        tk.Label(opt_frame, text="추첨 인원:", font=Fonts.CAPTION, bg="#0A1326", fg=Colors.TEXT_MUTED).pack(side="left", padx=4)

        self.var_count = tk.IntVar(value=1)
        combo = ttk.Combobox(opt_frame, textvariable=self.var_count, values=[1, 2, 3, 4, 5], width=3, state="readonly")
        combo.pack(side="left")

        # 3D 홀로그램 아크 디스플레이
        disp_card = tk.Frame(self, bg="#0D182E", highlightbackground=Colors.BORDER_CYAN, highlightthickness=1, padx=20, pady=30)
        disp_card.pack(fill="both", expand=True, padx=24, pady=24)

        self.lbl_sub_hint = tk.Label(disp_card, text="[ NEURAL SCANNER READY ] 지목할 발표자를 스캔하세요.", font=Fonts.BODY, fg=Colors.TEXT_MUTED, bg="#0D182E")
        self.lbl_sub_hint.pack(pady=(10, 20))

        # 아크 리액터 링 장식
        ring_box = tk.Frame(disp_card, bg="#0D182E")
        ring_box.pack(pady=10)

        self.lbl_candidate = tk.Label(ring_box, text="⚡ ARC CORE READY ⚡", font=("Consolas", 26, "bold"), fg=Colors.PRIMARY, bg="#0D182E")
        self.lbl_candidate.pack(pady=16)

        # 시작 버튼
        self.btn_roll = tk.Button(
            self,
            text="⚡ 퀀텀 뉴럴 스캔 시작 (발표자 추첨)",
            font=("Pretendard", 13, "bold"),
            bg=Colors.PRIMARY,
            fg="#050811",
            bd=0,
            padx=32,
            pady=12,
            cursor="hand2",
            command=self._start_roll
        )
        self.btn_roll.pack(pady=(0, 16))

        # 하단 당첨 히스토리
        hist_frame = tk.Frame(self, bg="#0B1528", padx=14, pady=8, highlightbackground=Colors.BORDER, highlightthickness=1)
        hist_frame.pack(fill="x", padx=24, pady=(0, 20))

        tk.Label(hist_frame, text="최근 발표자 기록: ", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg="#0B1528").pack(side="left")
        self.lbl_history = tk.Label(hist_frame, text="없음", font=Fonts.CAPTION, fg=Colors.TEXT, bg="#0B1528")
        self.lbl_history.pack(side="left", fill="x", expand=True)

        btn_clear = tk.Button(hist_frame, text="초기화", font=Fonts.TINY, bg="#132342", fg=Colors.TEXT_MUTED, bd=0, padx=8, pady=2, command=self._clear_history)
        btn_clear.pack(side="right")

    def _start_roll(self):
        if self.is_rolling:
            return
        if not self.students:
            messagebox.showwarning("안내", "추첨할 학생 명단이 없습니다.")
            return

        self.is_rolling = True
        self.btn_roll.configure(state="disabled", bg="#1E3A5F", fg="#64748B", text="양자 상태 중첩 연산 중... ⚛")
        self.lbl_sub_hint.configure(text="[ QUANTUM CALCULATION IN PROGRESS ] ✦ ✦ ✦", fg=Colors.ACCENT_PURPLE)

        count = self.var_count.get()
        candidates_pool = [s for s in self.students if s not in self.picked_history]
        if len(candidates_pool) < count:
            candidates_pool = list(self.students)

        self._animate_roll(step=0, max_steps=20, count=count, pool=candidates_pool)

    def _animate_roll(self, step: int, max_steps: int, count: int, pool: List[str]):
        if step < max_steps:
            temp_pick = random.sample(pool, min(count, len(pool)))
            self.lbl_candidate.configure(text="   ".join(temp_pick), fg=Colors.ACCENT_GLOW)
            delay = 40 + int((step / max_steps) ** 2 * 160)
            self.after(delay, lambda: self._animate_roll(step + 1, max_steps, count, pool))
        else:
            final_winners = random.sample(pool, min(count, len(pool)))
            self.lbl_candidate.configure(text="   ".join(final_winners), fg=Colors.PRIMARY)
            self.lbl_sub_hint.configure(text="🎉 [ TARGET ACQUIRED ] 축하합니다! 당첨되었습니다!", fg=Colors.SUCCESS)

            for w in final_winners:
                self.picked_history.append(w)
            self.lbl_history.configure(text=", ".join(self.picked_history[-8:]))

            self.is_rolling = False
            self.btn_roll.configure(state="normal", bg=Colors.PRIMARY, fg="#050811", text="⚡ 다시 스캔하기")

    def _clear_history(self):
        self.picked_history.clear()
        self.lbl_history.configure(text="초기화됨")


# =========================================================================
# 3. HUD 사이버 카운트다운 타이머 (빔프로젝터용 대형 네온)
# =========================================================================
class ModuClassTimerDialog(tk.Toplevel):
    """자비스 HUD 감성의 다크 네온 카운트다운 타이머"""

    def __init__(self, parent):
        super().__init__(parent)
        self.title("⌬ 모두의 대시보드 - HUD 사이버 타이머")
        self.geometry("640x500")
        self.minsize(520, 420)
        self.configure(bg="#050811")
        self.transient(parent)

        self.remaining_seconds = 300
        self.is_running = False
        self._timer_after_id = None

        self._build_ui()
        self._update_display()

    def _build_ui(self):
        top_bar = tk.Frame(self, bg="#050811", pady=16)
        top_bar.pack(fill="x")

        tk.Label(top_bar, text="⌬ MISSION TIMER", font=Fonts.BODY_BOLD, fg=Colors.PRIMARY, bg="#050811").pack(side="left", padx=24)

        presets = [("1분", 60), ("3분", 180), ("5분", 300), ("10분", 600), ("15분", 900), ("30분", 1800)]
        for label, sec in presets:
            btn = tk.Button(
                top_bar,
                text=label,
                font=Fonts.CAPTION_BOLD,
                bg="#0D182E",
                fg=Colors.ACCENT_GLOW,
                bd=0,
                padx=10,
                pady=5,
                cursor="hand2",
                command=lambda s=sec: self._set_timer(s)
            )
            btn.pack(side="left", padx=4)

        # 대형 디스플레이 영역
        center_frame = tk.Frame(self, bg="#050811")
        center_frame.pack(fill="both", expand=True)

        self.lbl_time = tk.Label(center_frame, text="05:00", font=("Consolas", 84, "bold"), fg=Colors.PRIMARY, bg="#050811")
        self.lbl_time.pack(expand=True)

        self.lbl_status = tk.Label(center_frame, text="[ STANDBY ] 미션 집중 활동을 시작하세요.", font=Fonts.SUBTITLE, fg=Colors.TEXT_MUTED, bg="#050811")
        self.lbl_status.pack(pady=(0, 20))

        # 컨트롤 버튼
        ctrl_frame = tk.Frame(self, bg="#050811", pady=24)
        ctrl_frame.pack(fill="x")

        self.btn_toggle = tk.Button(
            ctrl_frame,
            text="▶ 미션 카운트다운 가동",
            font=("Pretendard", 13, "bold"),
            bg=Colors.PRIMARY,
            fg="#050811",
            bd=0,
            padx=32,
            pady=12,
            cursor="hand2",
            command=self._toggle_timer
        )
        self.btn_toggle.pack(side="left", expand=True, padx=(40, 8))

        btn_reset = tk.Button(
            ctrl_frame,
            text="🔄 리셋",
            font=("Pretendard", 13, "normal"),
            bg="#1E293B",
            fg=Colors.TEXT,
            bd=0,
            padx=24,
            pady=12,
            cursor="hand2",
            command=self._reset_timer
        )
        btn_reset.pack(side="left", expand=True, padx=(8, 40))

    def _set_timer(self, seconds: int):
        self._stop_timer()
        self.remaining_seconds = seconds
        self._update_display()

    def _toggle_timer(self):
        if self.is_running:
            self._stop_timer()
        else:
            if self.remaining_seconds <= 0:
                self.remaining_seconds = 300
            self.is_running = True
            self.btn_toggle.configure(text="⏸ 일시 정지", bg=Colors.WARNING, fg="#050811")
            self.lbl_status.configure(text="[ MISSION ACTIVE ] 집중 카운트다운 진행 중... 🔥", fg=Colors.WARNING)
            self._tick()

    def _stop_timer(self):
        self.is_running = False
        if self._timer_after_id:
            self.after_cancel(self._timer_after_id)
            self._timer_after_id = None
        self.btn_toggle.configure(text="▶ 재개", bg=Colors.PRIMARY, fg="#050811")
        self.lbl_status.configure(text="[ PAUSED ] 일시 중단됨", fg=Colors.TEXT_MUTED)

    def _reset_timer(self):
        self._stop_timer()
        self.remaining_seconds = 300
        self._update_display()
        self.lbl_status.configure(text="[ STANDBY ] 미션 집중 활동을 시작하세요.", fg=Colors.TEXT_MUTED)

    def _tick(self):
        if not self.is_running:
            return
        if self.remaining_seconds > 0:
            self.remaining_seconds -= 1
            self._update_display()
            self._timer_after_id = self.after(1000, self._tick)
        else:
            self._stop_timer()
            self.lbl_time.configure(text="00:00", fg=Colors.DANGER)
            self.lbl_status.configure(text="⚡ TIME OVER! 모든 미션 시간이 종료되었습니다! ⚡", fg=Colors.DANGER)
            try:
                self.bell()
            except Exception:
                pass

    def _update_display(self):
        m = self.remaining_seconds // 60
        s = self.remaining_seconds % 60
        self.lbl_time.configure(text=f"{m:02d}:{s:02d}", fg=Colors.PRIMARY if self.remaining_seconds > 30 else Colors.DANGER)


# =========================================================================
# 4. 비주얼 홀로그램 활동기호 모달
# =========================================================================
class ModuActivitySymbolDialog(tk.Toplevel):
    """자비스 HUD 감성의 비주얼 홀로그램 수업 활동 기호"""

    SYMBOLS = [
        ("🗣️", "발표 · 브리핑", "자신의 분석과 생각을 또박또박 전달합니다.", "#271B0B", "#F59E0B", "#F59E0B"),
        ("👂", "경청 · 시그널 수신", "스피커와 동료의 의견에 온전히 집중합니다.", "#0B2236", "#38BDF8", "#00F0FF"),
        ("👥", "모둠 · 스쿼드 협동", "스쿼드 팀원들과 역할을 나누어 과제를 해결합니다.", "#08261B", "#34D399", "#10B981"),
        ("🤫", "개별 탐구 · 딥 씽킹", "외부 방해 없이 스스로 깊이 탐구하고 사유합니다.", "#1E1236", "#C084FC", "#A855F7"),
    ]

    def __init__(self, parent):
        super().__init__(parent)
        self.title("⌬ 모두의 대시보드 - 홀로그램 수업 활동 기호")
        self.geometry("780x560")
        self.minsize(700, 500)
        self.configure(bg=Colors.BG_VOID)
        self.transient(parent)

        self._build_ui()

    def _build_ui(self):
        top_bar = tk.Frame(self, bg="#0A1326", padx=24, pady=16, highlightbackground=Colors.BORDER, highlightthickness=1)
        top_bar.pack(fill="x")

        tk.Label(top_bar, text="⌬ 홀로그래픽 클래스 활동 기호", font=Fonts.TITLE_PAGE, fg=Colors.PRIMARY, bg="#0A1326").pack(side="left")
        tk.Label(top_bar, text="카드를 클릭하면 빔프로젝터용 대형 모드로 확대됩니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg="#0A1326").pack(side="left", padx=12)

        btn_close = tk.Button(top_bar, text="✕ 닫기", font=Fonts.CAPTION, bg="#111E38", fg=Colors.TEXT_MUTED, bd=0, padx=12, pady=6, cursor="hand2", command=self.destroy)
        btn_close.pack(side="right")

        cards_frame = tk.Frame(self, bg=Colors.BG_VOID, padx=20, pady=20)
        cards_frame.pack(fill="both", expand=True)

        for i, (emoji, title, desc, bg_c, fg_c, border_c) in enumerate(self.SYMBOLS):
            row = i // 2
            col = i % 2
            cards_frame.columnconfigure(col, weight=1)
            cards_frame.rowconfigure(row, weight=1)

            card = tk.Frame(cards_frame, bg=bg_c, highlightbackground=border_c, highlightthickness=1, padx=24, pady=24, cursor="hand2")
            card.grid(row=row, column=col, padx=12, pady=12, sticky="nsew")

            tk.Label(card, text=emoji, font=("Pretendard", 28), bg=bg_c).pack(anchor="w")
            tk.Label(card, text=title, font=Fonts.TITLE_CARD, fg=fg_c, bg=bg_c).pack(anchor="w", pady=(10, 4))
            tk.Label(card, text=desc, font=Fonts.BODY, fg=Colors.TEXT_MUTED, bg=bg_c, wraplength=280, justify="left").pack(anchor="w")

            card.bind("<Button-1>", lambda e, em=emoji, ti=title, de=desc, bgc=bg_c, fgc=fg_c: self._show_big_symbol(em, ti, de, bgc, fgc))
            for child in card.winfo_children():
                child.bind("<Button-1>", lambda e, em=emoji, ti=title, de=desc, bgc=bg_c, fgc=fg_c: self._show_big_symbol(em, ti, de, bgc, fgc))

    def _show_big_symbol(self, emoji: str, title: str, desc: str, bg_color: str, fg_color: str):
        top = tk.Toplevel(self)
        top.title(f"MISSION SYMBOL: {title}")
        top.geometry("680x540")
        top.configure(bg=bg_color)
        top.transient(self)

        tk.Label(top, text=emoji, font=("Pretendard", 110), bg=bg_color).pack(expand=True, pady=(40, 10))
        tk.Label(top, text=title, font=("Pretendard", 36, "bold"), fg=fg_color, bg=bg_color).pack(pady=10)
        tk.Label(top, text=desc, font=("Pretendard", 18), fg="#CBD5E1", bg=bg_color).pack(pady=(0, 40))

        tk.Button(top, text="화면 닫기", font=Fonts.BODY_BOLD, bg=Colors.PRIMARY, fg="#050811", bd=0, padx=24, pady=10, cursor="hand2", command=top.destroy).pack(pady=(0, 30))
