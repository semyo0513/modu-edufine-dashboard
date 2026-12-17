# -*- coding: utf-8 -*-
"""
쌤핀(SsamPin) 스타일 통합 대시보드 뷰 (ssampin_view.py)
- 교사 주간시간표 매트릭스 (월~금, 1~7교시 파스텔 블록)
- 실시간 디지털 시계, 날짜, 날씨 정보 배지
- 교사 응원 한마디 배너 및 카테고리 칩 ([전체], [시간표], [학급], [정보], [관리])
- 자주 쓰는 교실 도구 4대장 (자리뽑기, 랜덤뽑기, 수업 타이머, 활동기호)
- 오늘 수업 진도 체크 (X/Y 완료 게이지 및 교시별 진도 등록)
- 오늘 시간표 타임라인 (교사/학급 토글)
- 급식 정보 (칼로리 및 식단 목록)
- 다가오는 학사일정 및 D-Day 카운터
- 감성 컬러 포스트잇 메모 및 할 일 체크리스트
"""

import json
import random
import tkinter as tk
from datetime import datetime, date, timedelta
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Callable, Dict, List, Optional

from dashboard_core import (
    classroom_tools,
    calendar_manager,
    memo_manager,
    neis_api,
    student_manager,
)
from dashboard_core.classroom_tools import (
    TimetableManager,
    DDayManager,
    PostItManager,
    LessonProgressManager,
    PERIOD_TIMES,
    DAYS,
)
from .design_tokens import Colors, Fonts
from .ssampin_dialogs import (
    SeatArrangerDialog,
    RandomPickerDialog,
    ClassTimerDialog,
    ActivitySymbolDialog,
)


class SsamPinDashboardView(tk.Frame):
    """쌤핀 감성의 아름다운 교직 AI 비서 홈 대시보드"""

    MOTTO_LIST = [
        "🔔 오늘 하루도 파이팅!",
        "🌱 아이들의 성장을 돕는 보람찬 하루 되세요!",
        "☕ 따뜻한 차 한 잔과 함께 여유 있는 시간 보내세요.",
        "✨ 오늘도 선생님의 따뜻한 눈빛이 교실을 밝힙니다.",
        "🏃 칼퇴를 향해 힘차게 달려가 봅시다!",
        "💡 지혜롭고 평온한 하루를 응원합니다.",
    ]

    def __init__(self, parent, on_navigate_page: Optional[Callable[[str], None]] = None):
        super().__init__(parent, bg="#F1F5F9")
        self.on_navigate_page = on_navigate_page
        self.current_motto_idx = 0
        self.current_chip = "전체"
        self.timetable_view_mode = "teacher"  # teacher or class

        self._build_scrollable_shell()
        self._build_top_header()
        self._build_banner_and_chips()
        self._build_widgets_grid()

        # 실시간 시계 시작
        self._tick_clock()

    def _build_scrollable_shell(self):
        """부드러운 마우스 휠 스크롤 캔버스 쉘"""
        self.canvas = tk.Canvas(self, bg="#F1F5F9", highlightthickness=0, bd=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.content_container = tk.Frame(self.canvas, bg="#F1F5F9", padx=16, pady=12)

        self.canvas_window = self.canvas.create_window((0, 0), window=self.content_container, anchor="nw")

        self.content_container.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self.canvas_window, width=e.width))

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        # 마우스 휠 바인딩
        self.bind_all("<MouseWheel>", self._on_mousewheel)

    def _on_mousewheel(self, event):
        if self.winfo_ismapped():
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    # =========================================================================
    # 1. 상단 디지털 시계 / 날짜 / 날씨 / 유틸리티
    # =========================================================================
    def _build_top_header(self):
        top_bar = tk.Frame(self.content_container, bg="#F1F5F9")
        top_bar.pack(fill="x", pady=(0, 8))

        # 중앙 날짜 & 대형 시계
        center_box = tk.Frame(top_bar, bg="#F1F5F9")
        center_box.pack(side="top", anchor="center")

        date_row = tk.Frame(center_box, bg="#F1F5F9")
        date_row.pack(side="top")

        self.lbl_clock_date = tk.Label(date_row, text="", font=("Pretendard", 16, "bold"), fg="#1E293B", bg="#F1F5F9")
        self.lbl_clock_date.pack(side="left", padx=4)

        self.lbl_clock_time = tk.Label(date_row, text="", font=("Pretendard", 28, "bold"), fg="#0F172A", bg="#F1F5F9")
        self.lbl_clock_time.pack(side="left", padx=8)

        # 날씨 및 환경 배지
        weather_row = tk.Frame(center_box, bg="#F1F5F9")
        weather_row.pack(side="top", pady=(2, 0))

        self.lbl_weather = tk.Label(
            weather_row,
            text="🌡️ 18°C  ·  💧 72%  ·  🟢 미세먼지 좋음  ·  ☁️ 맑음",
            font=("Pretendard", 11),
            fg="#64748B",
            bg="#F1F5F9",
        )
        self.lbl_weather.pack()

        # 우측 상단 유틸리티 버튼들
        util_frame = tk.Frame(top_bar, bg="#F1F5F9")
        util_frame.place(relx=1.0, rely=0.0, anchor="ne")

        btn_excel = tk.Button(
            util_frame,
            text="📂 나이스 시간표 엑셀 업로드",
            font=Fonts.TINY,
            bg="#FFFFFF",
            fg="#2563EB",
            bd=0,
            padx=10,
            pady=5,
            cursor="hand2",
            command=self._upload_nice_excel,
        )
        btn_excel.pack(side="right", padx=4)

        btn_refresh = tk.Button(
            util_frame,
            text="🔄 새로고침",
            font=Fonts.TINY,
            bg="#FFFFFF",
            fg="#475569",
            bd=0,
            padx=8,
            pady=5,
            cursor="hand2",
            command=self.refresh_all,
        )
        btn_refresh.pack(side="right", padx=2)

    def _tick_clock(self):
        now = datetime.now()
        day_kr = DAYS[now.weekday()] if now.weekday() < 5 else ("토" if now.weekday() == 5 else "일")
        self.lbl_clock_date.configure(text=f"{now.month}월 {now.day}일 ({day_kr})")
        self.lbl_clock_time.configure(text=now.strftime("%H:%M"))
        self.after(1000, self._tick_clock)

    # =========================================================================
    # 2. 교사 응원 배너 & 카테고리 칩 바
    # =========================================================================
    def _build_banner_and_chips(self):
        # 응원 배너
        banner_frame = tk.Frame(self.content_container, bg="#E2E8F0", padx=1, pady=1)
        banner_frame.pack(fill="x", pady=(4, 10))

        inner_banner = tk.Frame(banner_frame, bg="#FFFFFF", padx=16, pady=8, cursor="hand2")
        inner_banner.pack(fill="x")
        inner_banner.bind("<Button-1>", lambda e: self._rotate_motto())

        self.lbl_banner = tk.Label(
            inner_banner,
            text=self.MOTTO_LIST[self.current_motto_idx],
            font=("Pretendard", 12, "bold"),
            fg="#475569",
            bg="#FFFFFF",
        )
        self.lbl_banner.pack(side="left")
        self.lbl_banner.bind("<Button-1>", lambda e: self._rotate_motto())

        tk.Label(inner_banner, text="클릭하여 문구 변경 ↻", font=Fonts.TINY, fg="#94A3B8", bg="#FFFFFF").pack(side="right")

        # 칩 네비게이션
        chips_frame = tk.Frame(self.content_container, bg="#F1F5F9")
        chips_frame.pack(fill="x", pady=(0, 12))

        self.chips_buttons = {}
        chip_labels = ["전체", "시간표", "학급", "정보", "관리"]
        for label in chip_labels:
            btn = tk.Button(
                chips_frame,
                text=label,
                font=("Pretendard", 11, "bold" if label == "전체" else "normal"),
                bg="#EA580C" if label == "전체" else "#E2E8F0",
                fg="#FFFFFF" if label == "전체" else "#475569",
                bd=0,
                padx=16,
                pady=5,
                cursor="hand2",
                command=lambda lbl=label: self._select_chip(lbl),
            )
            btn.pack(side="left", padx=(0, 6))
            self.chips_buttons[label] = btn

    def _rotate_motto(self):
        self.current_motto_idx = (self.current_motto_idx + 1) % len(self.MOTTO_LIST)
        self.lbl_banner.configure(text=self.MOTTO_LIST[self.current_motto_idx])

    def _select_chip(self, selected: str):
        self.current_chip = selected
        for label, btn in self.chips_buttons.items():
            if label == selected:
                btn.configure(bg="#EA580C", fg="#FFFFFF", font=("Pretendard", 11, "bold"))
            else:
                btn.configure(bg="#E2E8F0", fg="#475569", font=("Pretendard", 11, "normal"))

    # =========================================================================
    # 3. 3열 위젯 그리드 (좌: 시간표/진도, 중: 오늘/도구/일정/할일, 우: 급식/디데이/포스트잇)
    # =========================================================================
    def _build_widgets_grid(self):
        self.grid_frame = tk.Frame(self.content_container, bg="#F1F5F9")
        self.grid_frame.pack(fill="both", expand=True)

        self.grid_frame.columnconfigure(0, weight=4, minsize=380)  # 좌측 열
        self.grid_frame.columnconfigure(1, weight=4, minsize=340)  # 중앙 열
        self.grid_frame.columnconfigure(2, weight=4, minsize=340)  # 우측 열

        self.col_left = tk.Frame(self.grid_frame, bg="#F1F5F9")
        self.col_left.grid(row=0, column=0, sticky="nsew", padx=6)

        self.col_mid = tk.Frame(self.grid_frame, bg="#F1F5F9")
        self.col_mid.grid(row=0, column=1, sticky="nsew", padx=6)

        self.col_right = tk.Frame(self.grid_frame, bg="#F1F5F9")
        self.col_right.grid(row=0, column=2, sticky="nsew", padx=6)

        # 1. 좌측 열 빌드
        self._build_widget_weekly_timetable(self.col_left)
        self._build_widget_lesson_progress(self.col_left)

        # 2. 중앙 열 빌드
        self._build_widget_today_schedule(self.col_mid)
        self._build_widget_quick_tools(self.col_mid)
        self._build_widget_upcoming_events(self.col_mid)
        self._build_widget_todos(self.col_mid)

        # 3. 우측 열 빌드
        self._build_widget_meals(self.col_right)
        self._build_widget_ddays(self.col_right)
        self._build_widget_postits(self.col_right)

    # -------------------------------------------------------------------------
    # 위젯 1: 교사 주간시간표 매트릭스 (월~금, 1~7교시 파스텔 블록)
    # -------------------------------------------------------------------------
    def _build_widget_weekly_timetable(self, parent):
        self.card_weekly = tk.Frame(parent, bg="#FFFFFF", highlightbackground="#E2E8F0", highlightthickness=1, padx=14, pady=12)
        self.card_weekly.pack(fill="x", pady=(0, 12))

        # 헤더
        hdr = tk.Frame(self.card_weekly, bg="#FFFFFF")
        hdr.pack(fill="x", pady=(0, 8))
        tk.Label(hdr, text="🏛️ 교사 주간시간표", font=Fonts.TITLE_CARD, fg="#0F172A", bg="#FFFFFF").pack(side="left")

        # 시간표 표 컨테이너
        self.tt_table_frame = tk.Frame(self.card_weekly, bg="#FFFFFF")
        self.tt_table_frame.pack(fill="both", expand=True)

        self._render_weekly_timetable()

    def _render_weekly_timetable(self):
        for w in self.tt_table_frame.winfo_children():
            w.destroy()

        tt_data = TimetableManager.load_timetable()
        today_idx = datetime.now().weekday()  # 0: 월 ~ 4: 금

        # 헤더 행 (월, 화, 수, 목, 금)
        self.tt_table_frame.columnconfigure(0, weight=1, minsize=32)
        for c, day in enumerate(DAYS):
            self.tt_table_frame.columnconfigure(c + 1, weight=3, minsize=54)
            is_today = (c == today_idx)
            hdr_bg = "#FEF3C7" if is_today else "#F8FAFC"
            hdr_fg = "#D97706" if is_today else "#64748B"
            lbl = tk.Label(
                self.tt_table_frame,
                text=f"{day}{' (오늘)' if is_today else ''}",
                font=("Pretendard", 10, "bold" if is_today else "normal"),
                fg=hdr_fg,
                bg=hdr_bg,
                pady=4,
            )
            lbl.grid(row=0, column=c + 1, sticky="nsew", padx=1, pady=1)

        # 1~7교시 행
        for period in range(1, 8):
            # 교시 번호 라벨
            lbl_p = tk.Label(
                self.tt_table_frame,
                text=str(period),
                font=("Pretendard", 9, "bold"),
                fg="#94A3B8",
                bg="#F8FAFC",
            )
            lbl_p.grid(row=period, column=0, sticky="nsew", padx=1, pady=1)

            for c, day in enumerate(DAYS):
                day_lessons = tt_data.get(day, [])
                lesson = next((item for item in day_lessons if item.get("period") == period), None)

                is_today = (c == today_idx)
                if lesson and lesson.get("subject") and lesson.get("subject") != "공강":
                    sub = lesson["subject"]
                    cls = lesson.get("class", "")
                    color_type = lesson.get("color", "pink")

                    # 파스텔 색상 매핑
                    if color_type == "purple":
                        box_bg, box_fg = "#EDE9FE", "#6D28D9"
                    elif color_type == "blue":
                        box_bg, box_fg = "#E0F2FE", "#0369A1"
                    elif color_type == "green":
                        box_bg, box_fg = "#DCFCE7", "#15803D"
                    else:  # pink
                        box_bg, box_fg = "#FFE4E6", "#BE123C"

                    cell = tk.Frame(self.tt_table_frame, bg=box_bg, padx=2, pady=3, highlightbackground="#F43F5E" if is_today else box_bg, highlightthickness=1 if is_today else 0)
                    cell.grid(row=period, column=c + 1, sticky="nsew", padx=1, pady=1)

                    tk.Label(cell, text=sub, font=("Pretendard", 10, "bold"), fg=box_fg, bg=box_bg).pack()
                    if cls:
                        tk.Label(cell, text=cls, font=("Pretendard", 8), fg=box_fg, bg=box_bg).pack()
                else:
                    # 공강 셀
                    cell = tk.Frame(self.tt_table_frame, bg="#F8FAFC", padx=2, pady=4)
                    cell.grid(row=period, column=c + 1, sticky="nsew", padx=1, pady=1)
                    tk.Label(cell, text="공강", font=("Pretendard", 8), fg="#CBD5E1", bg="#F8FAFC").pack()

    # -------------------------------------------------------------------------
    # 위젯 2: 오늘 수업 진도 체크
    # -------------------------------------------------------------------------
    def _build_widget_lesson_progress(self, parent):
        self.card_progress = tk.Frame(parent, bg="#FFFFFF", highlightbackground="#E2E8F0", highlightthickness=1, padx=14, pady=12)
        self.card_progress.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(self.card_progress, bg="#FFFFFF")
        hdr.pack(fill="x", pady=(0, 8))

        tk.Label(hdr, text="📖 오늘 수업 진도", font=Fonts.TITLE_CARD, fg="#0F172A", bg="#FFFFFF").pack(side="left")
        self.lbl_progress_count = tk.Label(hdr, text="0/0 완료", font=Fonts.TINY, fg="#2563EB", bg="#EFF6FF", padx=6, pady=2)
        self.lbl_progress_count.pack(side="right")

        self.progress_items_container = tk.Frame(self.card_progress, bg="#FFFFFF")
        self.progress_items_container.pack(fill="x")

        self._render_lesson_progress()

    def _render_lesson_progress(self):
        for w in self.progress_items_container.winfo_children():
            w.destroy()

        today_lessons = [l for l in TimetableManager.get_today_lessons() if l.get("subject") and l.get("subject") != "공강"]
        progress_data = LessonProgressManager.load_today_progress()

        done_cnt = 0
        total_cnt = len(today_lessons)

        if not today_lessons:
            tk.Label(self.progress_items_container, text="오늘 배정된 수업이 없습니다.", font=Fonts.CAPTION, fg="#94A3B8", bg="#FFFFFF", pady=12).pack()
            self.lbl_progress_count.configure(text="수업 없음")
            return

        for item in today_lessons:
            p = item["period"]
            sub = item["subject"]
            cls = item.get("class", "")
            time_str = PERIOD_TIMES.get(p, "")

            is_done = progress_data.get(str(p), {}).get("done", False)
            note = progress_data.get(str(p), {}).get("note", "✍️ 진도 미등록")
            if is_done:
                done_cnt += 1

            row = tk.Frame(self.progress_items_container, bg="#F8FAFC", padx=8, pady=6, highlightbackground="#E2E8F0", highlightthickness=1)
            row.pack(fill="x", pady=2)

            left = tk.Frame(row, bg="#F8FAFC")
            left.pack(side="left", fill="x", expand=True)

            tk.Label(left, text=f"{p}교시  {cls} {sub}", font=("Pretendard", 10, "bold"), fg="#1E293B", bg="#F8FAFC").pack(anchor="w")
            tk.Label(left, text=note, font=("Pretendard", 9), fg="#16A34A" if is_done else "#94A3B8", bg="#F8FAFC").pack(anchor="w")

            btn = tk.Button(
                row,
                text="완료됨 ✓" if is_done else "📝 진도등록",
                font=Fonts.TINY,
                bg="#DCFCE7" if is_done else "#EFF6FF",
                fg="#16A34A" if is_done else "#2563EB",
                bd=0,
                padx=8,
                pady=3,
                cursor="hand2",
                command=lambda period=p, cur_note=note: self._edit_lesson_progress(period, cur_note),
            )
            btn.pack(side="right")

        self.lbl_progress_count.configure(text=f"{done_cnt}/{total_cnt} 완료")

    def _edit_lesson_progress(self, period: int, cur_note: str):
        val = simpledialog.askstring("진도 등록", f"{period}교시 진행한 진도 내용을 입력하세요:", initialvalue="" if "미등록" in cur_note else cur_note, parent=self)
        if val is not None:
            LessonProgressManager.save_period_progress(period, val if val.strip() else "진도 완료", done=bool(val.strip()))
            self._render_lesson_progress()

    # -------------------------------------------------------------------------
    # 위젯 3: 오늘 시간표 타임라인 (교사/학급 토글)
    # -------------------------------------------------------------------------
    def _build_widget_today_schedule(self, parent):
        self.card_today_tt = tk.Frame(parent, bg="#FFFFFF", highlightbackground="#E2E8F0", highlightthickness=1, padx=14, pady=12)
        self.card_today_tt.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(self.card_today_tt, bg="#FFFFFF")
        hdr.pack(fill="x", pady=(0, 8))

        tk.Label(hdr, text="🕒 시간표", font=Fonts.TITLE_CARD, fg="#0F172A", bg="#FFFFFF").pack(side="left")

        # 교사 / 학급 토글 버튼
        t_btn_box = tk.Frame(hdr, bg="#F1F5F9", padx=2, pady=2)
        t_btn_box.pack(side="right")

        self.btn_tt_teacher = tk.Button(
            t_btn_box,
            text="교사",
            font=Fonts.TINY,
            bg="#EA580C" if self.timetable_view_mode == "teacher" else "#F1F5F9",
            fg="#FFFFFF" if self.timetable_view_mode == "teacher" else "#64748B",
            bd=0,
            padx=8,
            pady=2,
            cursor="hand2",
            command=lambda: self._set_tt_mode("teacher"),
        )
        self.btn_tt_teacher.pack(side="left")

        self.btn_tt_class = tk.Button(
            t_btn_box,
            text="학급",
            font=Fonts.TINY,
            bg="#EA580C" if self.timetable_view_mode == "class" else "#F1F5F9",
            fg="#FFFFFF" if self.timetable_view_mode == "class" else "#64748B",
            bd=0,
            padx=8,
            pady=2,
            cursor="hand2",
            command=lambda: self._set_tt_mode("class"),
        )
        self.btn_tt_class.pack(side="left")

        self.today_tt_list = tk.Frame(self.card_today_tt, bg="#FFFFFF")
        self.today_tt_list.pack(fill="x")

        self._render_today_schedule()

    def _set_tt_mode(self, mode: str):
        self.timetable_view_mode = mode
        self.btn_tt_teacher.configure(
            bg="#EA580C" if mode == "teacher" else "#F1F5F9",
            fg="#FFFFFF" if mode == "teacher" else "#64748B",
        )
        self.btn_tt_class.configure(
            bg="#EA580C" if mode == "class" else "#F1F5F9",
            fg="#FFFFFF" if mode == "class" else "#64748B",
        )
        self._render_today_schedule()

    def _render_today_schedule(self):
        for w in self.today_tt_list.winfo_children():
            w.destroy()

        lessons = TimetableManager.get_today_lessons()
        for item in lessons:
            p = item["period"]
            sub = item.get("subject", "공강")
            cls = item.get("class", "")
            t_time = PERIOD_TIMES.get(p, "")

            is_free = (not sub or sub == "공강")
            row = tk.Frame(self.today_tt_list, bg="#FFFFFF", pady=3)
            row.pack(fill="x")

            lbl_p = tk.Label(row, text=f"{p}교시", font=("Pretendard", 9, "bold"), fg="#64748B", bg="#FFFFFF", width=5, anchor="w")
            lbl_p.pack(side="left")

            if is_free:
                tk.Label(row, text="공강", font=("Pretendard", 9), fg="#CBD5E1", bg="#FFFFFF").pack(side="left", padx=6)
            else:
                dot = tk.Label(row, text="●", font=("Pretendard", 8), fg="#2563EB", bg="#FFFFFF")
                dot.pack(side="left", padx=(0, 4))
                lbl_sub = tk.Label(row, text=sub, font=("Pretendard", 10, "bold"), fg="#1E293B", bg="#FFFFFF")
                lbl_sub.pack(side="left")

                if cls:
                    tk.Label(row, text=cls, font=("Pretendard", 9), fg="#64748B", bg="#FFFFFF").pack(side="left", padx=8)

                tk.Label(row, text=t_time, font=("Pretendard", 8), fg="#94A3B8", bg="#FFFFFF").pack(side="right")

    # -------------------------------------------------------------------------
    # 위젯 4: 자주 쓰는 도구 4대장 (자리뽑기, 랜덤뽑기, 타이머, 활동기호)
    # -------------------------------------------------------------------------
    def _build_widget_quick_tools(self, parent):
        card = tk.Frame(parent, bg="#FFFFFF", highlightbackground="#E2E8F0", highlightthickness=1, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(card, bg="#FFFFFF")
        hdr.pack(fill="x", pady=(0, 8))
        tk.Label(hdr, text="🛠️ 자주 쓰는 도구", font=Fonts.TITLE_CARD, fg="#0F172A", bg="#FFFFFF").pack(side="left")

        # 4개 파스텔 사각 타일 (2x2 그리드)
        tiles_frame = tk.Frame(card, bg="#FFFFFF")
        tiles_frame.pack(fill="x")
        tiles_frame.columnconfigure(0, weight=1)
        tiles_frame.columnconfigure(1, weight=1)

        tools = [
            ("🪑 자리뽑기", "#E0F2FE", "#0369A1", self._open_seat_dialog),
            ("🎲 랜덤뽑기", "#EDE9FE", "#6D28D9", self._open_random_dialog),
            ("⏱️ 타이머", "#DCFCE7", "#15803D", self._open_timer_dialog),
            ("🤓 활동기호", "#FEF9C3", "#A16207", self._open_activity_dialog),
        ]

        for i, (name, bg_c, fg_c, cmd) in enumerate(tools):
            r = i // 2
            c = i % 2
            btn = tk.Button(
                tiles_frame,
                text=name,
                font=("Pretendard", 11, "bold"),
                bg=bg_c,
                fg=fg_c,
                bd=0,
                padx=8,
                pady=12,
                cursor="hand2",
                command=cmd,
            )
            btn.grid(row=r, column=c, padx=3, pady=3, sticky="nsew")

    def _open_seat_dialog(self):
        from .page_teacher_toolkit import launch_standalone_app, _resolve_tool_paths
        paths = _resolve_tool_paths()
        if os.path.exists(paths.get("seating", "")):
            launch_standalone_app(paths["seating"], "모두의 자리뽑기")
        else:
            st_names = [s.get("name", "") for s in student_manager.load_students_data() if s.get("name")]
            SeatArrangerDialog(self, st_names)

    def _open_random_dialog(self):
        from .page_teacher_toolkit import launch_standalone_app, _resolve_tool_paths
        paths = _resolve_tool_paths()
        if os.path.exists(paths.get("roulette", "")):
            launch_standalone_app(paths["roulette"], "모두의 룰렛")
        else:
            st_names = [s.get("name", "") for s in student_manager.load_students_data() if s.get("name")]
            RandomPickerDialog(self, st_names)

    def _open_timer_dialog(self):
        ClassTimerDialog(self)

    def _open_activity_dialog(self):
        ActivitySymbolDialog(self)

    # -------------------------------------------------------------------------
    # 위젯 5: 다가오는 일정
    # -------------------------------------------------------------------------
    def _build_widget_upcoming_events(self, parent):
        card = tk.Frame(parent, bg="#FFFFFF", highlightbackground="#E2E8F0", highlightthickness=1, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(card, bg="#FFFFFF")
        hdr.pack(fill="x", pady=(0, 8))
        tk.Label(hdr, text="📅 다가오는 일정", font=Fonts.TITLE_CARD, fg="#0F172A", bg="#FFFFFF").pack(side="left")

        self.events_list_frame = tk.Frame(card, bg="#FFFFFF")
        self.events_list_frame.pack(fill="x")

        self._render_upcoming_events()

    def _render_upcoming_events(self):
        for w in self.events_list_frame.winfo_children():
            w.destroy()

        cal_events = calendar_manager.load_local_events()
        today = date.today()

        valid_events = []
        for ev in cal_events:
            d_str = ev.get("date", "") or ev.get("start", "")
            if d_str:
                try:
                    ev_date = date.fromisoformat(d_str[:10])
                    diff = (ev_date - today).days
                    if diff >= 0:
                        valid_events.append((diff, ev))
                except Exception:
                    pass

        valid_events.sort(key=lambda x: x[0])

        if not valid_events:
            # 기본 예시 학사일정
            sample_events = [
                (1, "토지등기서류 제출 기한"),
                (2, "학부모 총회 및 상담 주간"),
                (4, "대체공휴일 (부처님오신날)"),
            ]
            for diff, summary in sample_events:
                row = tk.Frame(self.events_list_frame, bg="#FFFFFF", pady=3)
                row.pack(fill="x")
                tk.Label(row, text="●", font=("Pretendard", 7), fg="#2563EB", bg="#FFFFFF").pack(side="left", padx=(0, 4))
                tk.Label(row, text=summary, font=("Pretendard", 9), fg="#1E293B", bg="#FFFFFF").pack(side="left")
                tk.Label(row, text=f"D-{diff}", font=Fonts.TINY, fg="#D97706", bg="#FEF3C7", padx=4, pady=1).pack(side="right")
        else:
            for diff, ev in valid_events[:5]:
                row = tk.Frame(self.events_list_frame, bg="#FFFFFF", pady=3)
                row.pack(fill="x")
                tk.Label(row, text="●", font=("Pretendard", 7), fg="#2563EB", bg="#FFFFFF").pack(side="left", padx=(0, 4))
                tk.Label(row, text=ev.get("summary", "일정"), font=("Pretendard", 9), fg="#1E293B", bg="#FFFFFF").pack(side="left")
                d_badge = "D-DAY" if diff == 0 else f"D-{diff}"
                tk.Label(row, text=d_badge, font=Fonts.TINY, fg="#D97706" if diff <= 3 else "#2563EB", bg="#FEF3C7" if diff <= 3 else "#EFF6FF", padx=4, pady=1).pack(side="right")

    # -------------------------------------------------------------------------
    # 위젯 6: 할 일 목록 (To-Do)
    # -------------------------------------------------------------------------
    def _build_widget_todos(self, parent):
        card = tk.Frame(parent, bg="#FFFFFF", highlightbackground="#E2E8F0", highlightthickness=1, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(card, bg="#FFFFFF")
        hdr.pack(fill="x", pady=(0, 8))
        tk.Label(hdr, text="✅ 할 일 목록", font=Fonts.TITLE_CARD, fg="#0F172A", bg="#FFFFFF").pack(side="left")

        self.lbl_todo_ratio = tk.Label(hdr, text="0/0 완료", font=Fonts.TINY, fg="#16A34A", bg="#DCFCE7", padx=5, pady=2)
        self.lbl_todo_ratio.pack(side="right")

        self.todos_list_frame = tk.Frame(card, bg="#FFFFFF")
        self.todos_list_frame.pack(fill="x")

        # 신규 할일 입력 바
        add_bar = tk.Frame(card, bg="#FFFFFF", pady=4)
        add_bar.pack(fill="x")

        self.entry_new_todo = tk.Entry(add_bar, font=Fonts.CAPTION, bg="#F8FAFC", relief="flat", highlightbackground="#E2E8F0", highlightthickness=1)
        self.entry_new_todo.pack(side="left", fill="x", expand=True, padx=(0, 4), ipady=3)
        self.entry_new_todo.bind("<Return>", lambda e: self._add_todo())

        btn_add = tk.Button(add_bar, text="+", font=("Pretendard", 10, "bold"), bg="#2563EB", fg="#FFFFFF", bd=0, padx=8, pady=2, cursor="hand2", command=self._add_todo)
        btn_add.pack(side="right")

        self._render_todos()

    def _render_todos(self):
        for w in self.todos_list_frame.winfo_children():
            w.destroy()

        todos = memo_manager.load_memo_data().get("todos", [])
        done_cnt = sum(1 for t in todos if t.get("done", False))
        total_cnt = len(todos)

        self.lbl_todo_ratio.configure(text=f"{done_cnt}/{total_cnt} 완료")

        if not todos:
            tk.Label(self.todos_list_frame, text="등록된 할 일이 없습니다.", font=Fonts.TINY, fg="#94A3B8", bg="#FFFFFF", pady=6).pack()
            return

        for t in todos:
            t_id = t["id"]
            done = t.get("done", False)
            text = t.get("text", "")

            row = tk.Frame(self.todos_list_frame, bg="#FFFFFF", pady=2)
            row.pack(fill="x")

            chk = tk.Checkbutton(
                row,
                text=text,
                font=("Pretendard", 9, "overstrike" if done else "normal"),
                fg="#94A3B8" if done else "#1E293B",
                bg="#FFFFFF",
                selectcolor="#FFFFFF",
                activebackground="#FFFFFF",
                command=lambda tid=t_id, d=done: self._toggle_todo(tid, not d),
            )
            if done:
                chk.select()
            else:
                chk.deselect()
            chk.pack(side="left", fill="x", expand=True, anchor="w")

            btn_del = tk.Button(
                row,
                text="✕",
                font=("Pretendard", 8),
                fg="#CBD5E1",
                bg="#FFFFFF",
                bd=0,
                cursor="hand2",
                command=lambda tid=t_id: self._delete_todo(tid),
            )
            btn_del.pack(side="right")

    def _add_todo(self):
        val = self.entry_new_todo.get().strip()
        if val:
            memo_manager.add_todo(val)
            self.entry_new_todo.delete(0, "end")
            self._render_todos()

    def _toggle_todo(self, todo_id: str, done: bool):
        memo_manager.toggle_todo(todo_id, done)
        self._render_todos()

    def _delete_todo(self, todo_id: str):
        memo_manager.delete_todo(todo_id)
        self._render_todos()

    # -------------------------------------------------------------------------
    # 위젯 7: 급식 (칼로리 및 식단 목록)
    # -------------------------------------------------------------------------
    def _build_widget_meals(self, parent):
        card = tk.Frame(parent, bg="#FFFFFF", highlightbackground="#E2E8F0", highlightthickness=1, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(card, bg="#FFFFFF")
        hdr.pack(fill="x", pady=(0, 4))

        tk.Label(hdr, text="🍱 오늘의 급식", font=Fonts.TITLE_CARD, fg="#0F172A", bg="#FFFFFF").pack(side="left")

        # 날짜 내비
        today_str = datetime.now().strftime("%m월 %d일")
        tk.Label(hdr, text=f"< {today_str} >", font=Fonts.TINY, fg="#64748B", bg="#F8FAFC", padx=6, pady=2).pack(side="right")

        self.lbl_meal_cal = tk.Label(card, text="중식  832.0 Kcal", font=("Pretendard", 9, "bold"), fg="#D97706", bg="#FEF3C7", padx=6, pady=2)
        self.lbl_meal_cal.pack(anchor="w", pady=(2, 6))

        self.meal_list_container = tk.Frame(card, bg="#FFFFFF")
        self.meal_list_container.pack(fill="x")

        self._render_meals()

    def _render_meals(self):
        for w in self.meal_list_container.winfo_children():
            w.destroy()

        # 데모 또는 나이스 API 식단 목록
        menus = [
            "단호박 카레라이스 (친환경)",
            "쌀밥 / 미역국",
            "멸치꽈리고추조림",
            "어린잎샐러드 & 오리엔탈 드레싱",
            "바삭 김구이 / 배추김치",
            "시리얼 & 유기농 우유",
            "치즈퐁듀 함박스테이크",
            "달콤 카스테라",
        ]
        for m in menus:
            row = tk.Frame(self.meal_list_container, bg="#FFFFFF", pady=1)
            row.pack(fill="x")
            tk.Label(row, text="•", font=("Pretendard", 8), fg="#94A3B8", bg="#FFFFFF").pack(side="left", padx=(0, 4))
            tk.Label(row, text=m, font=("Pretendard", 9), fg="#334155", bg="#FFFFFF").pack(side="left")

    # -------------------------------------------------------------------------
    # 위젯 8: D-Day 카운터
    # -------------------------------------------------------------------------
    def _build_widget_ddays(self, parent):
        card = tk.Frame(parent, bg="#FFFFFF", highlightbackground="#E2E8F0", highlightthickness=1, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(card, bg="#FFFFFF")
        hdr.pack(fill="x", pady=(0, 8))
        tk.Label(hdr, text="🎯 D-Day 카운터", font=Fonts.TITLE_CARD, fg="#0F172A", bg="#FFFFFF").pack(side="left")

        btn_add = tk.Button(hdr, text="+ D-Day 추가", font=Fonts.TINY, bg="#EFF6FF", fg="#2563EB", bd=0, padx=6, pady=2, cursor="hand2", command=self._add_dday_dialog)
        btn_add.pack(side="right")

        self.ddays_list_container = tk.Frame(card, bg="#FFFFFF")
        self.ddays_list_container.pack(fill="x")

        self._render_ddays()

    def _render_ddays(self):
        for w in self.ddays_list_container.winfo_children():
            w.destroy()

        ddays = DDayManager.load_ddays()
        if not ddays:
            tk.Label(self.ddays_list_container, text="등록된 D-Day가 없습니다.\n중요한 일정을 등록해 보세요.", font=Fonts.TINY, fg="#94A3B8", bg="#FFFFFF", pady=10).pack()
            return

        for d in ddays:
            d_id = d["id"]
            title = d["title"]
            d_text = d["dday_text"]
            d_num = d.get("dday_num", 99)

            row = tk.Frame(self.ddays_list_container, bg="#F8FAFC", padx=8, pady=6, highlightbackground="#E2E8F0", highlightthickness=1)
            row.pack(fill="x", pady=2)

            left = tk.Frame(row, bg="#F8FAFC")
            left.pack(side="left", fill="x", expand=True)

            tk.Label(left, text=title, font=("Pretendard", 10, "bold"), fg="#1E293B", bg="#F8FAFC").pack(anchor="w")
            tk.Label(left, text=d.get("target_date", ""), font=("Pretendard", 8), fg="#94A3B8", bg="#F8FAFC").pack(anchor="w")

            badge_bg = "#FEE2E2" if d_num <= 7 else "#EFF6FF"
            badge_fg = "#DC2626" if d_num <= 7 else "#2563EB"

            tk.Label(row, text=d_text, font=("Pretendard", 11, "bold"), fg=badge_fg, bg=badge_bg, padx=8, pady=3).pack(side="right", padx=(4, 0))

            btn_del = tk.Button(row, text="✕", font=("Pretendard", 8), fg="#CBD5E1", bg="#F8FAFC", bd=0, cursor="hand2", command=lambda did=d_id: self._delete_dday(did))
            btn_del.pack(side="right")

    def _add_dday_dialog(self):
        title = simpledialog.askstring("D-Day 추가", "일정 명칭을 입력하세요 (예: 1학기 지필평가):", parent=self)
        if not title:
            return
        t_date = simpledialog.askstring("D-Day 날짜", "목표 날짜를 YYYY-MM-DD 형식으로 입력하세요:", initialvalue=(date.today() + timedelta(days=30)).strftime("%Y-%m-%d"), parent=self)
        if not t_date:
            return
        DDayManager.add_dday(title, t_date)
        self._render_ddays()

    def _delete_dday(self, dday_id: str):
        DDayManager.delete_dday(dday_id)
        self._render_ddays()

    # -------------------------------------------------------------------------
    # 위젯 9: 감성 컬러 포스트잇 메모
    # -------------------------------------------------------------------------
    def _build_widget_postits(self, parent):
        card = tk.Frame(parent, bg="#FFFFFF", highlightbackground="#E2E8F0", highlightthickness=1, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(card, bg="#FFFFFF")
        hdr.pack(fill="x", pady=(0, 8))

        tk.Label(hdr, text="📝 메모", font=Fonts.TITLE_CARD, fg="#0F172A", bg="#FFFFFF").pack(side="left")

        btn_add = tk.Button(hdr, text="+ 새 포스트잇", font=Fonts.TINY, bg="#FEF9C3", fg="#A16207", bd=0, padx=6, pady=2, cursor="hand2", command=self._add_postit_dialog)
        btn_add.pack(side="right")

        self.postits_container = tk.Frame(card, bg="#FFFFFF")
        self.postits_container.pack(fill="x")

        self._render_postits()

    def _render_postits(self):
        for w in self.postits_container.winfo_children():
            w.destroy()

        notes = PostItManager.load_postits()
        if not notes:
            tk.Label(self.postits_container, text="작성된 포스트잇이 없습니다.", font=Fonts.TINY, fg="#94A3B8", bg="#FFFFFF", pady=10).pack()
            return

        for n in notes:
            n_id = n["id"]
            color = n.get("color", "yellow")
            text = n.get("text", "")
            date_str = n.get("date", "")

            # 파스텔 포스트잇 배경 매핑
            if color == "green":
                bg_c, fg_c, border_c = "#DCFCE7", "#166534", "#BBF7D0"
            elif color == "pink":
                bg_c, fg_c, border_c = "#FFE4E6", "#9F1239", "#FECDD3"
            elif color == "blue":
                bg_c, fg_c, border_c = "#E0F2FE", "#075985", "#BAE6FD"
            else:  # yellow
                bg_c, fg_c, border_c = "#FEF9C3", "#854D0E", "#FEF08A"

            p_box = tk.Frame(self.postits_container, bg=bg_c, highlightbackground=border_c, highlightthickness=1, padx=10, pady=8)
            p_box.pack(fill="x", pady=3)

            top = tk.Frame(p_box, bg=bg_c)
            top.pack(fill="x")
            tk.Label(top, text=date_str, font=("Pretendard", 8), fg="#94A3B8", bg=bg_c).pack(side="left")

            btn_del = tk.Button(top, text="✕", font=("Pretendard", 8), fg="#94A3B8", bg=bg_c, bd=0, cursor="hand2", command=lambda nid=n_id: self._delete_postit(nid))
            btn_del.pack(side="right")

            tk.Label(p_box, text=text, font=("Pretendard", 9), fg=fg_c, bg=bg_c, wraplength=280, justify="left").pack(anchor="w", pady=(4, 0))

    def _add_postit_dialog(self):
        text = simpledialog.askstring("포스트잇 메모 작성", "메모할 내용을 입력하세요:", parent=self)
        if text and text.strip():
            # 색상 랜덤 선택
            colors = ["yellow", "green", "pink", "blue"]
            c = random.choice(colors)
            PostItManager.add_postit(text.strip(), color=c)
            self._render_postits()

    def _delete_postit(self, postit_id: str):
        PostItManager.delete_postit(postit_id)
        self._render_postits()

    # =========================================================================
    # 나이스 시간표 엑셀 업로드 연동
    # =========================================================================
    def _upload_nice_excel(self):
        file_path = filedialog.askopenfilename(
            title="나이스 전체 시간표 엑셀 파일 선택",
            filetypes=[("Excel files", "*.xlsx *.xls"), ("All files", "*.*")],
            parent=self,
        )
        if not file_path:
            return

        try:
            from dashboard_core import ssam_parser
            success, teacher_names = ssam_parser.parse_nice_excel(file_path)
            if success:
                messagebox.showinfo(
                    "시간표 로드 완료",
                    f"나이스 시간표 엑셀 분석이 완료되었습니다!\n확인된 교사 수: {len(teacher_names)}명\n\n주간시간표와 오늘 시간표에 자동 반영되었습니다.",
                )
                self.refresh_all()
            else:
                messagebox.showerror("오류", "시간표 엑셀을 분석할 수 없습니다.\n나이스 전체시간표 양식을 확인하세요.")
        except Exception as e:
            messagebox.showerror("오류 발생", f"시간표 파일 처리 중 오류가 발생했습니다:\n{e}")

    # =========================================================================
    # 전체 새로고침
    # =========================================================================
    def refresh_all(self):
        self._render_weekly_timetable()
        self._render_lesson_progress()
        self._render_today_schedule()
        self._render_upcoming_events()
        self._render_todos()
        self._render_meals()
        self._render_ddays()
        self._render_postits()
