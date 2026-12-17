# -*- coding: utf-8 -*-
"""
쌤핀(SsamPin) 교실 도구 팝업 다이얼로그 모음 (ssampin_dialogs.py)
1. 자리뽑기 (4분단 x 6줄 책상 배치 시각화, 랜덤 섞기, 클립보드 복사)
2. 랜덤뽑기 (애니메이션 룰렛 발표자 추첨기, N명 추첨, 중복 제외)
3. 수업 타이머 (교실 빔프로젝터용 대형 카운트다운 타이머, 1/3/5/10/15분 퀵버튼)
4. 활동기호 (개별/짝/모둠/경청 대형 시각 기호 모달)
"""

import math
import random
import time
import tkinter as tk
from tkinter import messagebox, ttk
from typing import List, Optional

from .design_tokens import Colors, Fonts


# =========================================================================
# 1. 자리뽑기 다이얼로그
# =========================================================================
class SeatArrangerDialog(tk.Toplevel):
    """4분단 x 6줄 책상 배치도 팝업"""

    def __init__(self, parent, student_names: Optional[List[str]] = None):
        super().__init__(parent)
        self.title("🪑 쌤핀 교실 자리 배치도 (자리뽑기)")
        self.geometry("860x680")
        self.minsize(760, 580)
        self.configure(bg="#F8FAFC")
        self.transient(parent)

        if not student_names or len(student_names) == 0:
            self.students = [f"학생 {i+1}" for i in range(24)]
        else:
            self.students = list(student_names)

        # 4분단 x 6줄 = 24석 (학생 수에 따라 확장)
        self.cols = 4  # 분단 수
        self.rows = max(6, math.ceil(len(self.students) / self.cols))
        self.total_seats = self.cols * self.rows
        self.current_arrangement = list(self.students) + ["(빈자리)"] * (self.total_seats - len(self.students))

        self._build_ui()
        self._render_seats()

    def _build_ui(self):
        # 상단 툴바
        top_bar = tk.Frame(self, bg="#FFFFFF", bd=0, padx=20, pady=12)
        top_bar.pack(fill="x", side="top")

        lbl_title = tk.Label(top_bar, text="🪑 우리 반 자리 배치도", font=Fonts.TITLE_PAGE, fg=Colors.TEXT, bg="#FFFFFF")
        lbl_title.pack(side="left")

        lbl_sub = tk.Label(top_bar, text=f" (총 {len(self.students)}명 / {self.cols}분단 {self.rows}줄)", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg="#FFFFFF")
        lbl_sub.pack(side="left", padx=6)

        btn_close = tk.Button(top_bar, text="✕ 닫기", font=Fonts.CAPTION, bg="#F1F5F9", fg=Colors.TEXT, bd=0, padx=12, pady=6, cursor="hand2", command=self.destroy)
        btn_close.pack(side="right", padx=(8, 0))

        btn_copy = tk.Button(top_bar, text="📋 텍스트 복사", font=Fonts.CAPTION, bg="#F1F5F9", fg=Colors.TEXT, bd=0, padx=12, pady=6, cursor="hand2", command=self._copy_to_clipboard)
        btn_copy.pack(side="right", padx=4)

        btn_shuffle = tk.Button(top_bar, text="🎲 자리 무작위 섞기", font=Fonts.BUTTON, bg="#2563EB", fg="#FFFFFF", bd=0, padx=16, pady=6, cursor="hand2", command=self._shuffle_seats)
        btn_shuffle.pack(side="right", padx=4)

        # 칠판 / 교탁 안내 바
        board_frame = tk.Frame(self, bg="#1E293B", pady=8)
        board_frame.pack(fill="x", padx=20, pady=(12, 8))
        tk.Label(board_frame, text="━━━━━ 칠 판  &  교 탁 (앞) ━━━━━", font=Fonts.SUBTITLE, fg="#F8FAFC", bg="#1E293B").pack()

        # 책상 그리드 컨테이너
        self.seats_container = tk.Frame(self, bg="#F8FAFC", padx=20, pady=10)
        self.seats_container.pack(fill="both", expand=True)

        # 하단 안내
        bot_bar = tk.Frame(self, bg="#F8FAFC", pady=8)
        bot_bar.pack(fill="x", side="bottom")
        tk.Label(bot_bar, text="💡 팁: '자리 무작위 섞기'를 누르면 학생 배치가 자동으로 섞이며, 텍스트 복사로 메신저나 문서에 바로 붙여넣을 수 있습니다.", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#F8FAFC").pack()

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
                name = self.current_arrangement[idx] if idx < len(self.current_arrangement) else "(빈자리)"
                is_empty = (name == "(빈자리)")

                card_bg = "#FFFFFF" if not is_empty else "#F1F5F9"
                border_color = "#E2E8F0" if not is_empty else "#CBD5E1"
                text_color = "#1E293B" if not is_empty else "#94A3B8"

                seat_box = tk.Frame(self.seats_container, bg=card_bg, highlightbackground=border_color, highlightthickness=1, padx=8, pady=10)
                seat_box.grid(row=r, column=c, padx=8, pady=6, sticky="nsew")

                tk.Label(seat_box, text=f"{c+1}분단-{r+1}열", font=Fonts.TINY, fg="#94A3B8", bg=card_bg).pack(anchor="w")
                lbl_name = tk.Label(seat_box, text=name, font=Fonts.TITLE_CARD, fg=text_color, bg=card_bg)
                lbl_name.pack(pady=4)

                idx += 1

    def _shuffle_seats(self):
        shuffled = list(self.students)
        random.shuffle(shuffled)
        self.current_arrangement = shuffled + ["(빈자리)"] * (self.total_seats - len(shuffled))
        self._render_seats()

    def _copy_to_clipboard(self):
        lines = ["[우리 반 자리 배치도]", "---- (칠판 / 교탁) ----"]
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
        messagebox.showinfo("복사 완료", "자리 배치도가 클립보드에 복사되었습니다.\n원하는 곳에 Ctrl+V 하세요.")


# =========================================================================
# 2. 랜덤뽑기 다이얼로그 (룰렛/추첨 애니메이션)
# =========================================================================
class RandomPickerDialog(tk.Toplevel):
    """학생 발표자/당첨자 랜덤 추첨 팝업"""

    def __init__(self, parent, student_names: Optional[List[str]] = None):
        super().__init__(parent)
        self.title("🎲 쌤핀 랜덤 발표자 뽑기")
        self.geometry("540x520")
        self.minsize(480, 460)
        self.configure(bg="#F8FAFC")
        self.transient(parent)

        if not student_names or len(student_names) == 0:
            self.students = [f"학생 {i+1}" for i in range(24)]
        else:
            self.students = list(student_names)

        self.picked_history: List[str] = []
        self.is_rolling = False

        self._build_ui()

    def _build_ui(self):
        # 상단 설정 바
        top_bar = tk.Frame(self, bg="#FFFFFF", padx=16, pady=12)
        top_bar.pack(fill="x")

        tk.Label(top_bar, text="🎲 랜덤 발표자 뽑기", font=Fonts.TITLE_PAGE, fg=Colors.TEXT, bg="#FFFFFF").pack(side="left")

        # 추첨 인원 선택
        opt_frame = tk.Frame(top_bar, bg="#FFFFFF")
        opt_frame.pack(side="right")
        tk.Label(opt_frame, text="추첨 인원:", font=Fonts.CAPTION, bg="#FFFFFF", fg=Colors.TEXT_MUTED).pack(side="left", padx=4)

        self.var_count = tk.IntVar(value=1)
        combo = ttk.Combobox(opt_frame, textvariable=self.var_count, values=[1, 2, 3, 4, 5], width=3, state="readonly")
        combo.pack(side="left")

        # 대형 디스플레이 영역 (룰렛 화면)
        disp_card = tk.Frame(self, bg="#FFFFFF", highlightbackground="#E2E8F0", highlightthickness=1, padx=20, pady=30)
        disp_card.pack(fill="both", expand=True, padx=20, pady=20)

        self.lbl_sub_hint = tk.Label(disp_card, text="오늘의 행운의 주인공은 누구일까요?", font=Fonts.BODY, fg=Colors.TEXT_MUTED, bg="#FFFFFF")
        self.lbl_sub_hint.pack(pady=(10, 20))

        self.lbl_candidate = tk.Label(disp_card, text="🎯", font=("Pretendard", 36, "bold"), fg="#2563EB", bg="#FFFFFF")
        self.lbl_candidate.pack(pady=20)

        # 시작 버튼
        self.btn_roll = tk.Button(
            self,
            text="✨ 발표자 추첨 시작!",
            font=("Pretendard", 14, "bold"),
            bg="#2563EB",
            fg="#FFFFFF",
            bd=0,
            padx=30,
            pady=12,
            cursor="hand2",
            command=self._start_roll
        )
        self.btn_roll.pack(pady=(0, 16))

        # 하단 당첨 기록
        hist_frame = tk.Frame(self, bg="#F1F5F9", padx=12, pady=8)
        hist_frame.pack(fill="x", padx=20, pady=(0, 16))

        tk.Label(hist_frame, text="최근 발표자: ", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg="#F1F5F9").pack(side="left")
        self.lbl_history = tk.Label(hist_frame, text="아직 없음", font=Fonts.CAPTION, fg="#1E293B", bg="#F1F5F9")
        self.lbl_history.pack(side="left", fill="x", expand=True)

        btn_clear_hist = tk.Button(hist_frame, text="기록 초기화", font=Fonts.TINY, bg="#E2E8F0", bd=0, padx=6, pady=2, command=self._clear_history)
        btn_clear_hist.pack(side="right")

    def _start_roll(self):
        if self.is_rolling:
            return
        if not self.students:
            messagebox.showwarning("안내", "추첨할 학생 명단이 없습니다.")
            return

        self.is_rolling = True
        self.btn_roll.configure(state="disabled", bg="#94A3B8", text="추첨 중...")
        self.lbl_sub_hint.configure(text="두구두구두구... 🥁")

        count = self.var_count.get()
        # 후보 학생 풀 (중복 방지 선호)
        candidates_pool = [s for s in self.students if s not in self.picked_history]
        if len(candidates_pool) < count:
            candidates_pool = list(self.students)  # 모두 뽑혔으면 리셋

        self._animate_roll(step=0, max_steps=18, count=count, pool=candidates_pool)

    def _animate_roll(self, step: int, max_steps: int, count: int, pool: List[str]):
        if step < max_steps:
            # 빠르게 랜덤 이름 표시
            temp_pick = random.sample(pool, min(count, len(pool)))
            self.lbl_candidate.configure(text="   ".join(temp_pick), fg="#64748B")
            delay = 50 + int((step / max_steps) ** 2 * 150)
            self.after(delay, lambda: self._animate_roll(step + 1, max_steps, count, pool))
        else:
            # 최종 확정
            final_winners = random.sample(pool, min(count, len(pool)))
            self.lbl_candidate.configure(text="   ".join(final_winners), fg="#2563EB")
            self.lbl_sub_hint.configure(text="🎉 축하합니다! 발표해 주세요! 🎉")

            for w in final_winners:
                self.picked_history.append(w)
            self.lbl_history.configure(text=", ".join(self.picked_history[-8:]))

            self.is_rolling = False
            self.btn_roll.configure(state="normal", bg="#2563EB", text="✨ 다시 추첨하기")

    def _clear_history(self):
        self.picked_history.clear()
        self.lbl_history.configure(text="초기화됨")


# =========================================================================
# 3. 수업 타이머 다이얼로그 (빔프로젝터 대형 시계)
# =========================================================================
class ClassTimerDialog(tk.Toplevel):
    """교실 프로젝터용 대형 카운트다운 타이머"""

    def __init__(self, parent):
        super().__init__(parent)
        self.title("⏱️ 쌤핀 교실 수업 타이머")
        self.geometry("600x480")
        self.minsize(500, 400)
        self.configure(bg="#0F172A")  # 몰입감 있는 다크 네이비 배경
        self.transient(parent)

        self.remaining_seconds = 300  # 기본 5분
        self.is_running = False
        self._timer_after_id = None

        self._build_ui()
        self._update_display()

    def _build_ui(self):
        # 상단 프리셋 버튼 바
        top_bar = tk.Frame(self, bg="#0F172A", pady=16)
        top_bar.pack(fill="x")

        tk.Label(top_bar, text="수업 집중 타이머", font=Fonts.BODY, fg="#94A3B8", bg="#0F172A").pack(side="left", padx=20)

        presets = [("1분", 60), ("3분", 180), ("5분", 300), ("10분", 600), ("15분", 900)]
        for label, sec in presets:
            btn = tk.Button(
                top_bar,
                text=label,
                font=Fonts.CAPTION,
                bg="#1E293B",
                fg="#F8FAFC",
                bd=0,
                padx=10,
                pady=4,
                cursor="hand2",
                command=lambda s=sec: self._set_timer(s)
            )
            btn.pack(side="left", padx=4)

        # 대형 시간 표시
        center_frame = tk.Frame(self, bg="#0F172A")
        center_frame.pack(fill="both", expand=True)

        self.lbl_time = tk.Label(center_frame, text="05:00", font=("Pretendard", 72, "bold"), fg="#38BDF8", bg="#0F172A")
        self.lbl_time.pack(expand=True)

        self.lbl_status = tk.Label(center_frame, text="학습 활동을 시작하세요", font=Fonts.SUBTITLE, fg="#94A3B8", bg="#0F172A")
        self.lbl_status.pack(pady=(0, 20))

        # 컨트롤 버튼 (시작, 일시정지, 리셋)
        ctrl_frame = tk.Frame(self, bg="#0F172A", pady=20)
        ctrl_frame.pack(fill="x")

        self.btn_toggle = tk.Button(
            ctrl_frame,
            text="▶ 시작",
            font=("Pretendard", 13, "bold"),
            bg="#2563EB",
            fg="#FFFFFF",
            bd=0,
            padx=28,
            pady=10,
            cursor="hand2",
            command=self._toggle_timer
        )
        self.btn_toggle.pack(side="left", expand=True, padx=(40, 6))

        btn_reset = tk.Button(
            ctrl_frame,
            text="🔄 리셋",
            font=("Pretendard", 13, "normal"),
            bg="#334155",
            fg="#F8FAFC",
            bd=0,
            padx=24,
            pady=10,
            cursor="hand2",
            command=self._reset_timer
        )
        btn_reset.pack(side="left", expand=True, padx=(6, 40))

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
            self.btn_toggle.configure(text="⏸ 일시정지", bg="#F59E0B")
            self.lbl_status.configure(text="집중하여 활동 중입니다... 🔥", fg="#F59E0B")
            self._tick()

    def _stop_timer(self):
        self.is_running = False
        if self._timer_after_id:
            self.after_cancel(self._timer_after_id)
            self._timer_after_id = None
        self.btn_toggle.configure(text="▶ 시작", bg="#2563EB")
        self.lbl_status.configure(text="일시 정지됨", fg="#94A3B8")

    def _reset_timer(self):
        self._stop_timer()
        self.remaining_seconds = 300
        self._update_display()
        self.lbl_status.configure(text="학습 활동을 시작하세요", fg="#94A3B8")

    def _tick(self):
        if not self.is_running:
            return
        if self.remaining_seconds > 0:
            self.remaining_seconds -= 1
            self._update_display()
            self._timer_after_id = self.after(1000, self._tick)
        else:
            self._stop_timer()
            self.lbl_time.configure(text="00:00", fg="#EF4444")
            self.lbl_status.configure(text="⏰ 시간이 모두 종료되었습니다! 🔔", fg="#EF4444")
            try:
                self.bell()
            except Exception:
                pass

    def _update_display(self):
        m = self.remaining_seconds // 60
        s = self.remaining_seconds % 60
        self.lbl_time.configure(text=f"{m:02d}:{s:02d}", fg="#38BDF8" if self.remaining_seconds > 30 else "#F87171")


# =========================================================================
# 4. 활동기호 다이얼로그 (수업 모드 시각 기호)
# =========================================================================
class ActivitySymbolDialog(tk.Toplevel):
    """교실 프로젝터용 수업 활동 기호 안내 모달"""

    SYMBOLS = [
        ("🗣️", "발표 · 말하기", "자신의 생각을 또박또박 친구들에게 표현해요", "#FEF3C7", "#D97706"),
        ("👂", "경청 · 귀기울이기", "선생님과 친구의 이야기에 집중하고 경청해요", "#DBEAFE", "#2563EB"),
        ("👥", "모둠 협동 활동", "짝 또는 모둠 친구들과 서로 돕고 상의해요", "#DCFCE7", "#16A34A"),
        ("🤫", "개별 탐구 · 생각하기", "조용히 스스로 깊이 생각하며 문제를 해결해요", "#EDE9FE", "#7C3AED"),
    ]

    def __init__(self, parent):
        super().__init__(parent)
        self.title("🤓 쌤핀 수업 활동 기호 안내")
        self.geometry("740x540")
        self.minsize(680, 480)
        self.configure(bg="#F8FAFC")
        self.transient(parent)

        self._build_ui()

    def _build_ui(self):
        top_bar = tk.Frame(self, bg="#FFFFFF", padx=20, pady=16)
        top_bar.pack(fill="x")

        tk.Label(top_bar, text="🤓 오늘의 수업 활동 기호", font=Fonts.TITLE_PAGE, fg=Colors.TEXT, bg="#FFFFFF").pack(side="left")
        tk.Label(top_bar, text="카드를 클릭하면 전체 화면으로 크게 확대됩니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg="#FFFFFF").pack(side="left", padx=10)

        btn_close = tk.Button(top_bar, text="✕ 닫기", font=Fonts.CAPTION, bg="#F1F5F9", fg=Colors.TEXT, bd=0, padx=12, pady=6, cursor="hand2", command=self.destroy)
        btn_close.pack(side="right")

        # 4개 카드 그리드
        cards_frame = tk.Frame(self, bg="#F8FAFC", padx=20, pady=20)
        cards_frame.pack(fill="both", expand=True)

        for i, (emoji, title, desc, bg_color, fg_color) in enumerate(self.SYMBOLS):
            row = i // 2
            col = i % 2
            cards_frame.columnconfigure(col, weight=1)
            cards_frame.rowconfigure(row, weight=1)

            card = tk.Frame(cards_frame, bg="#FFFFFF", highlightbackground="#E2E8F0", highlightthickness=1, padx=20, pady=24, cursor="hand2")
            card.grid(row=row, column=col, padx=12, pady=12, sticky="nsew")

            badge = tk.Frame(card, bg=bg_color, padx=12, pady=8)
            badge.pack(anchor="w")
            tk.Label(badge, text=emoji, font=("Pretendard", 24), bg=bg_color).pack(side="left")

            tk.Label(card, text=title, font=Fonts.TITLE_CARD, fg=fg_color, bg="#FFFFFF").pack(anchor="w", pady=(12, 4))
            tk.Label(card, text=desc, font=Fonts.BODY, fg=Colors.TEXT_MUTED, bg="#FFFFFF", wraplength=260, justify="left").pack(anchor="w")

            # 클릭 시 대형 확대 모달
            card.bind("<Button-1>", lambda e, em=emoji, ti=title, de=desc, bgc=bg_color, fgc=fg_color: self._show_big_symbol(em, ti, de, bgc, fgc))
            for child in card.winfo_children():
                child.bind("<Button-1>", lambda e, em=emoji, ti=title, de=desc, bgc=bg_color, fgc=fg_color: self._show_big_symbol(em, ti, de, bgc, fgc))

    def _show_big_symbol(self, emoji: str, title: str, desc: str, bg_color: str, fg_color: str):
        top = tk.Toplevel(self)
        top.title(f"수업 활동: {title}")
        top.geometry("640x520")
        top.configure(bg=bg_color)
        top.transient(self)

        tk.Label(top, text=emoji, font=("Pretendard", 96), bg=bg_color).pack(expand=True, pady=(40, 10))
        tk.Label(top, text=title, font=("Pretendard", 32, "bold"), fg=fg_color, bg=bg_color).pack(pady=10)
        tk.Label(top, text=desc, font=("Pretendard", 16), fg="#334155", bg=bg_color).pack(pady=(0, 40))

        tk.Button(top, text="화면 닫기", font=Fonts.BODY, bg="#FFFFFF", fg="#1E293B", bd=0, padx=20, pady=8, cursor="hand2", command=top.destroy).pack(pady=(0, 30))
