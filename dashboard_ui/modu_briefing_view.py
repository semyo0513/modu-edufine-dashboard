# -*- coding: utf-8 -*-
"""모두의 대시보드 - AI비서 홈 브리핑 뷰 (modu_briefing_view.py)
- 디자인 컨셉: 아이언맨 자비스(JARVIS) HUD & 애플 비전OS 글래스모피즘 3D 융합
- 나이스(NEIS) 교육정보 개방포털 실시간 완벽 연동:
  1) 실시간 급식 정보 (오늘/이전/이후 날짜 이동, 주간 식단표, 칼로리, 영양/원산지)
  2) 실시간 학급별 시간표 (1~3학년, 1~10반 자유 선택 실시간 나이스 API 조회)
  3) 실시간 학사일정 레이더 (NEIS 학사일정 연동, D-Day 카운터 및 연간 일정 조회)
  4) 3D 하이퍼 주간시간표 & 전교사 시간표 파싱 및 교사 선택 연동 (8교시 지원)
  5) 시간표 교체 시스템, 협의회 공강 추천, 특별실 예약, 옵시디언 그래프 뷰 연동
  6) 학급별(1-7, 1-9 등) 수업 진도 기록 및 상태 관리
"""

import json
import random
import threading
import tkinter as tk
from datetime import datetime, date, timedelta
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Callable, Dict, List, Optional, Any

from dashboard_core import (
    calendar_manager,
    classroom_tools,
    config_manager,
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
from dashboard_core.timetable_system import (
    get_timetable_system,
)
from .design_tokens import Colors, Fonts
from .jarvis_anim import JarvisArcReactorCanvas
from .obsidian_graph import ObsidianGraphCanvas
from .modu_dialogs import (
    ModuSeatArrangerDialog,
    ModuRandomPickerDialog,
    ModuClassTimerDialog,
    ModuActivitySymbolDialog,
)
from .modu_timetable_dialogs import (
    TimetableExchangeDialog,
    MeetingTimeFinderDialog,
    SpecialRoomBookingDialog,
)


class ModuJarvisBriefingView(tk.Frame):
    """아이언맨 자비스 감성의 3D 입체 사이버 AI비서 홈 대시보드"""

    JARVIS_BRIEFINGS = [
        "⌬ JARVIS: 박창순 선생님, 교직 AI비서 시스템이 정상 가동 중입니다. 나이스 실시간 데이터가 동기화되었습니다.",
        "⌬ JARVIS: 오늘 예정된 결재 및 공람 문서를 스캔할 준비가 완료되었습니다. 칼퇴 미션을 향해 함께 전진하시죠.",
        "⌬ JARVIS: 교실 수업 진도와 출결 데이터가 완벽하게 준비되었습니다. 아이들과 호흡하는 빛나는 수업을 응원합니다.",
        "⌬ JARVIS: 오늘의 급식 식단 및 학급별 시간표가 나이스 서버로부터 성공적으로 수신되었습니다.",
        "⌬ JARVIS: 시스템 동기화율 100%. 학사 일정과 D-Day 타겟을 실시간 레이더로 추적하고 있습니다.",
        "⌬ JARVIS: 전교사 시간표 데이터 분석 완료. 협의회 공강 시간 분석 및 특별실 예약 관리가 활성화되었습니다.",
    ]

    def __init__(self, parent, on_navigate_page: Optional[Callable[[str], None]] = None):
        super().__init__(parent, bg=Colors.BG_VOID)
        self.on_navigate_page = on_navigate_page
        self.cfg = config_manager.load_config()
        self.current_briefing_idx = 0
        self.current_chip = "AI비서 전체"
        self.timetable_view_mode = "class"  # 기본 모드: 나이스 학급 시간표 ("class" or "teacher")

        # 시간표 시스템 싱글톤
        self.ts = get_timetable_system()
        teachers = self.ts.get_all_teacher_names()
        self.selected_teacher = "박창순" if "박창순" in teachers else (teachers[0] if teachers else "박창순")

        # 나이스 실시간 캐시
        self.meal_date = datetime.now()
        self.cached_meal_data: Dict[str, Any] = {}
        self.cached_neis_timetable: List[Dict[str, str]] = []
        self.cached_academic_events: List[Dict[str, str]] = []

        # 학급 시간표 선택 변수 (NEIS)
        self.var_grade = tk.StringVar(value=str(self.cfg.get("grade", "1")))
        self.var_class = tk.StringVar(value=str(self.cfg.get("class", "7")))

        # 레이아웃 구성
        self._build_scrollable_shell()
        self._build_jarvis_top_hud()
        self._build_briefing_banner_and_chips()
        self._build_3d_widgets_grid()

        # 비동기 나이스 데이터 초기 동기화
        self._fetch_all_neis_data_async()

        # 실시간 디지털 시계 틱
        self._tick_hud_clock()

    def _build_scrollable_shell(self):
        """사이버 스페이스 스크롤 캔버스"""
        self.canvas = tk.Canvas(self, bg=Colors.BG_VOID, highlightthickness=0, bd=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.content_container = tk.Frame(self.canvas, bg=Colors.BG_VOID, padx=20, pady=14)

        self.canvas_window = self.canvas.create_window((0, 0), window=self.content_container, anchor="nw")

        self.content_container.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self.canvas_window, width=e.width))

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.bind_all("<MouseWheel>", self._on_mousewheel)

    def _on_mousewheel(self, event):
        if self.winfo_ismapped():
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    # =========================================================================
    # 1. 최상단: JARVIS HUD AI비서 헤더 (아크 리액터 애니메이션 & 3D 시계)
    # =========================================================================
    def _build_jarvis_top_hud(self):
        hud_frame = tk.Frame(self.content_container, bg="#070D1A", highlightbackground=Colors.BORDER, highlightthickness=1, padx=16, pady=10)
        hud_frame.pack(fill="x", pady=(0, 10))

        # 좌측: 학교 정보 & 상태 배지
        left_box = tk.Frame(hud_frame, bg="#070D1A")
        left_box.pack(side="left")

        core_row = tk.Frame(left_box, bg="#070D1A")
        core_row.pack(anchor="w")

        tk.Label(core_row, text="⌬", font=("Consolas", 16, "bold"), fg=Colors.PRIMARY, bg="#070D1A").pack(side="left")
        sch_title = f" {self.cfg.get('school_name', '') or '우리 학교'} AI비서"
        tk.Label(core_row, text=sch_title, font=("Pretendard", 12, "bold"), fg=Colors.PRIMARY, bg="#070D1A").pack(side="left")

        self.badge_sync = tk.Label(core_row, text=" NEIS LINKED ", font=("Consolas", 8, "bold"), fg="#050811", bg=Colors.SUCCESS, padx=5, pady=1)
        self.badge_sync.pack(side="left", padx=8)

        self.lbl_weather = tk.Label(
            left_box,
            text=f"NEIS CODE: {self.cfg.get('school_code', '') or '미설정'} ({self.cfg.get('office_code', 'S10')})  ·  AIR OPTIMAL  ·  온도 18°C",
            font=("Consolas", 9),
            fg=Colors.TEXT_MUTED,
            bg="#070D1A",
        )
        self.lbl_weather.pack(anchor="w", pady=(3, 0))

        # 중앙 좌: 자비스 아크 리액터 홀로그램 애니메이션
        reactor_box = tk.Frame(hud_frame, bg="#070D1A")
        reactor_box.pack(side="left", padx=(20, 10))
        self.arc_reactor = JarvisArcReactorCanvas(reactor_box, size=74, bg="#070D1A")
        self.arc_reactor.pack()

        # 중앙: 대형 사이버 디지털 시계 & 날짜
        center_box = tk.Frame(hud_frame, bg="#070D1A")
        center_box.pack(side="left", expand=True)

        self.lbl_hud_date = tk.Label(center_box, text="", font=("Pretendard", 11, "bold"), fg=Colors.ACCENT_GLOW, bg="#070D1A")
        self.lbl_hud_date.pack()

        self.lbl_hud_time = tk.Label(center_box, text="", font=("Consolas", 28, "bold"), fg=Colors.PRIMARY, bg="#070D1A")
        self.lbl_hud_time.pack()

        # 우측: 나이스 즉시 동기화 버튼들
        right_box = tk.Frame(hud_frame, bg="#070D1A")
        right_box.pack(side="right")

        btn_sync = tk.Button(
            right_box,
            text="⚡ 나이스 데이터 실시간 동기화",
            font=Fonts.CAPTION_BOLD,
            bg="#0C203B",
            fg=Colors.PRIMARY,
            activebackground="#13335E",
            activeforeground="#FFFFFF",
            bd=0,
            padx=12,
            pady=4,
            cursor="hand2",
            command=self._fetch_all_neis_data_async,
        )
        btn_sync.pack(side="top", pady=2)

        btn_row = tk.Frame(right_box, bg="#070D1A")
        btn_row.pack(side="top", pady=2)

        btn_excel = tk.Button(
            btn_row,
            text="📂 시간표 엑셀/CSV 업로드",
            font=Fonts.TINY,
            bg="#0D182E",
            fg=Colors.TEXT_MUTED,
            bd=0,
            padx=8,
            pady=3,
            cursor="hand2",
            command=self._upload_nice_excel,
        )
        btn_excel.pack(side="left", padx=2)

        btn_graph = tk.Button(
            btn_row,
            text="🔮 옵시디언 그래프",
            font=Fonts.TINY,
            bg="#1E1B4B",
            fg="#A78BFA",
            bd=0,
            padx=8,
            pady=3,
            cursor="hand2",
            command=self._open_obsidian_dialog,
        )
        btn_graph.pack(side="left", padx=2)

    def _tick_hud_clock(self):
        now = datetime.now()
        day_kr = DAYS[now.weekday()] if now.weekday() < 5 else ("토" if now.weekday() == 5 else "일")
        self.lbl_hud_date.configure(text=f"{now.year}.{now.month:02d}.{now.day:02d} ({day_kr}) · KST")
        self.lbl_hud_time.configure(text=now.strftime("%H:%M:%S"))
        try:
            if self.winfo_exists():
                self.after(1000, self._tick_hud_clock)
        except Exception:
            pass

    # =========================================================================
    # 2. 자비스 AI 음성 브리핑 홀로그램 배너 & 카테고리 HUD 칩
    # =========================================================================
    def _build_briefing_banner_and_chips(self):
        banner_border = tk.Frame(self.content_container, bg=Colors.BORDER_CYAN, padx=1, pady=1)
        banner_border.pack(fill="x", pady=(0, 10))

        inner_banner = tk.Frame(banner_border, bg="#0B172B", padx=16, pady=8, cursor="hand2")
        inner_banner.pack(fill="x")
        inner_banner.bind("<Button-1>", lambda e: self._rotate_briefing())

        self.lbl_briefing = tk.Label(
            inner_banner,
            text=self.JARVIS_BRIEFINGS[self.current_briefing_idx],
            font=("Pretendard", 11, "bold"),
            fg=Colors.TEXT,
            bg="#0B172B",
        )
        self.lbl_briefing.pack(side="left")
        self.lbl_briefing.bind("<Button-1>", lambda e: self._rotate_briefing())

        tk.Label(inner_banner, text="[ 클릭하여 브리핑 변경 ↻ ]", font=Fonts.TINY, fg=Colors.ACCENT_GLOW, bg="#0B172B").pack(side="right")

        chips_frame = tk.Frame(self.content_container, bg=Colors.BG_VOID)
        chips_frame.pack(fill="x", pady=(0, 12))

        self.chips_buttons = {}
        chip_labels = ["AI비서 전체", "3D 타임라인", "학급 AI비서", "미션 인텔리전스", "행정 포털"]
        for label in chip_labels:
            is_active = (label == "AI비서 전체")
            btn = tk.Button(
                chips_frame,
                text=label,
                font=Fonts.CAPTION_BOLD,
                bg=Colors.PRIMARY if is_active else "#0D182E",
                fg="#050811" if is_active else Colors.TEXT_MUTED,
                bd=0,
                padx=16,
                pady=6,
                cursor="hand2",
                command=lambda lbl=label: self._select_chip(lbl),
            )
            btn.pack(side="left", padx=(0, 6))
            self.chips_buttons[label] = btn

    def _rotate_briefing(self):
        self.current_briefing_idx = (self.current_briefing_idx + 1) % len(self.JARVIS_BRIEFINGS)
        self.lbl_briefing.configure(text=self.JARVIS_BRIEFINGS[self.current_briefing_idx])

    def _select_chip(self, selected: str):
        """상단 5대 카테고리 칩 선택 시 실제 위젯 화면 동적 전환 및 필터링"""
        self.current_chip = selected
        for label, btn in self.chips_buttons.items():
            if label == selected:
                btn.configure(bg=Colors.PRIMARY, fg="#050811")
            else:
                btn.configure(bg="#0D182E", fg=Colors.TEXT_MUTED)

        if selected == "AI비서 전체":
            self.col_left.grid(row=0, column=0, sticky="nsew", padx=6)
            self.col_mid.grid(row=0, column=1, sticky="nsew", padx=6)
            self.col_right.grid(row=0, column=2, sticky="nsew", padx=6)
            self.grid_frame.columnconfigure(0, weight=4, minsize=380)
            self.grid_frame.columnconfigure(1, weight=4, minsize=360)
            self.grid_frame.columnconfigure(2, weight=4, minsize=360)
        elif selected == "3D 타임라인":
            self.col_left.grid(row=0, column=0, sticky="nsew", padx=6)
            self.col_mid.grid(row=0, column=1, sticky="nsew", padx=6)
            self.col_right.grid_remove()
            self.grid_frame.columnconfigure(0, weight=6, minsize=480)
            self.grid_frame.columnconfigure(1, weight=5, minsize=420)
            self.grid_frame.columnconfigure(2, weight=0, minsize=0)
        elif selected == "학급 AI비서":
            self.col_left.grid_remove()
            self.col_mid.grid(row=0, column=0, sticky="nsew", padx=6)
            self.col_right.grid(row=0, column=1, sticky="nsew", padx=6)
            self.grid_frame.columnconfigure(0, weight=5, minsize=440)
            self.grid_frame.columnconfigure(1, weight=5, minsize=440)
            self.grid_frame.columnconfigure(2, weight=0, minsize=0)
        elif selected == "미션 인텔리전스":
            self.col_left.grid_remove()
            self.col_mid.grid_remove()
            self.col_right.grid(row=0, column=0, sticky="nsew", padx=6)
            self.grid_frame.columnconfigure(0, weight=1, minsize=600)
            self.grid_frame.columnconfigure(1, weight=0, minsize=0)
            self.grid_frame.columnconfigure(2, weight=0, minsize=0)
        elif selected == "행정 포털":
            if self.on_navigate_page:
                self.on_navigate_page("approval")

    # =========================================================================
    # 3. 3열 3D 홀로그래픽 매트릭스 그리드
    # =========================================================================
    def _build_3d_widgets_grid(self):
        self.grid_frame = tk.Frame(self.content_container, bg=Colors.BG_VOID)
        self.grid_frame.pack(fill="both", expand=True)

        self.grid_frame.columnconfigure(0, weight=4, minsize=400)
        self.grid_frame.columnconfigure(1, weight=4, minsize=370)
        self.grid_frame.columnconfigure(2, weight=4, minsize=370)

        self.col_left = tk.Frame(self.grid_frame, bg=Colors.BG_VOID)
        self.col_left.grid(row=0, column=0, sticky="nsew", padx=6)

        self.col_mid = tk.Frame(self.grid_frame, bg=Colors.BG_VOID)
        self.col_mid.grid(row=0, column=1, sticky="nsew", padx=6)

        self.col_right = tk.Frame(self.grid_frame, bg=Colors.BG_VOID)
        self.col_right.grid(row=0, column=2, sticky="nsew", padx=6)

        # 1. Sector 1 (좌측)
        self._build_widget_weekly_matrix(self.col_left)
        self._build_widget_neural_sync_progress(self.col_left)

        # 2. Sector 2 (중앙)
        self._build_widget_timeline_orbit(self.col_mid)
        self._build_widget_hyper_tools(self.col_mid)
        self._build_widget_radar_events(self.col_mid)
        self._build_widget_mission_todos(self.col_mid)

        # 3. Sector 3 (우측)
        self._build_widget_vital_meals(self.col_right)
        self._build_widget_quantum_ddays(self.col_right)
        self._build_widget_glass_notes(self.col_right)

    # -------------------------------------------------------------------------
    # 위젯 1: 교사 하이퍼 주간시간표 매트릭스 (나이스 48명 전교사 실시간 연동)
    # -------------------------------------------------------------------------
    def _build_widget_weekly_matrix(self, parent):
        card = tk.Frame(parent, bg="#0D182E", highlightbackground=Colors.BORDER, highlightthickness=1, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(card, bg="#0D182E")
        hdr.pack(fill="x", pady=(0, 8))
        tk.Label(hdr, text="🏛️ 하이퍼 주간시간표", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg="#0D182E").pack(side="left")

        # 교사명 선택 콤보박스
        t_box = tk.Frame(hdr, bg="#0D182E")
        t_box.pack(side="right")
        tk.Label(t_box, text="교사:", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#0D182E").pack(side="left", padx=(0, 4))

        self.var_teacher = tk.StringVar(value=self.selected_teacher)
        self.cb_teacher = ttk.Combobox(
            t_box,
            textvariable=self.var_teacher,
            values=self.ts.get_all_teacher_names(),
            state="readonly",
            width=9,
        )
        self.cb_teacher.pack(side="left")
        self.cb_teacher.bind("<<ComboboxSelected>>", lambda e: self._on_teacher_changed())

        self.tt_table_frame = tk.Frame(card, bg="#0D182E")
        self.tt_table_frame.pack(fill="both", expand=True)

        self._render_weekly_matrix()

    def _on_teacher_changed(self):
        self.selected_teacher = self.var_teacher.get()
        self._render_weekly_matrix()
        self._render_timeline_orbit()
        self._render_neural_progress()

    def _render_weekly_matrix(self):
        for w in self.tt_table_frame.winfo_children():
            w.destroy()

        weekly = self.ts.get_teacher_weekly(self.selected_teacher)
        today_idx = datetime.now().weekday()

        self.tt_table_frame.columnconfigure(0, weight=1, minsize=28)
        for c, day in enumerate(DAYS):
            self.tt_table_frame.columnconfigure(c + 1, weight=3, minsize=52)
            is_today = (c == today_idx)
            hdr_bg = "#0C2A4D" if is_today else "#091224"
            hdr_fg = Colors.PRIMARY if is_today else Colors.TEXT_MUTED
            border_c = Colors.BORDER_CYAN if is_today else Colors.BORDER

            lbl_f = tk.Frame(self.tt_table_frame, bg=hdr_bg, highlightbackground=border_c, highlightthickness=1)
            lbl_f.grid(row=0, column=c + 1, sticky="nsew", padx=1, pady=1)

            lbl = tk.Label(
                lbl_f,
                text=f"{day}{' [오늘]' if is_today else ''}",
                font=("Pretendard", 9, "bold" if is_today else "normal"),
                fg=hdr_fg,
                bg=hdr_bg,
                pady=3,
            )
            lbl.pack()

        # 1~8교시 전체 렌더링
        for period in range(1, 9):
            lbl_p = tk.Label(
                self.tt_table_frame,
                text=str(period),
                font=("Consolas", 9, "bold"),
                fg=Colors.TEXT_MUTED,
                bg="#080E1C",
            )
            lbl_p.grid(row=period, column=0, sticky="nsew", padx=1, pady=1)

            for c, day in enumerate(DAYS):
                day_lessons = weekly.get(day, [])
                lesson = next((item for item in day_lessons if item.get("period") == period), None)
                is_today = (c == today_idx)

                if lesson and lesson.get("subject") and lesson.get("subject") != "공강":
                    sub = lesson["subject"]
                    cls = lesson.get("class", "")
                    color_type = lesson.get("color", "purple")

                    if color_type == "purple":
                        box_bg, box_fg, border_c = Colors.MATRIX_PURPLE_BG, Colors.MATRIX_PURPLE_FG, Colors.MATRIX_PURPLE_BORDER
                    elif color_type == "blue":
                        box_bg, box_fg, border_c = Colors.MATRIX_CYAN_BG, Colors.MATRIX_CYAN_FG, Colors.MATRIX_CYAN_BORDER
                    elif color_type == "green":
                        box_bg, box_fg, border_c = Colors.MATRIX_EMERALD_BG, Colors.MATRIX_EMERALD_FG, Colors.MATRIX_EMERALD_BORDER
                    elif color_type == "cyan":
                        box_bg, box_fg, border_c = "#082C3D", "#38BDF8", "#0284C7"
                    elif color_type == "yellow":
                        box_bg, box_fg, border_c = "#2B2207", "#FBBF24", "#D97706"
                    else:  # pink
                        box_bg, box_fg, border_c = Colors.MATRIX_PINK_BG, Colors.MATRIX_PINK_FG, Colors.MATRIX_PINK_BORDER

                    if is_today:
                        border_c = Colors.PRIMARY

                    cell = tk.Frame(self.tt_table_frame, bg=box_bg, padx=1, pady=3, highlightbackground=border_c, highlightthickness=1)
                    cell.grid(row=period, column=c + 1, sticky="nsew", padx=1, pady=1)

                    tk.Label(cell, text=sub, font=("Pretendard", 9, "bold"), fg=box_fg, bg=box_bg).pack()
                    if cls:
                        tk.Label(cell, text=cls, font=("Pretendard", 8), fg=box_fg, bg=box_bg).pack()
                else:
                    cell = tk.Frame(self.tt_table_frame, bg=Colors.MATRIX_EMPTY_BG, padx=1, pady=3)
                    cell.grid(row=period, column=c + 1, sticky="nsew", padx=1, pady=1)
                    tk.Label(cell, text="—", font=("Pretendard", 8), fg=Colors.MATRIX_EMPTY_FG, bg=Colors.MATRIX_EMPTY_BG).pack()

    # -------------------------------------------------------------------------
    # 위젯 2: 학급별 수업 진도 기록 및 관리
    # -------------------------------------------------------------------------
    def _build_widget_neural_sync_progress(self, parent):
        card = tk.Frame(parent, bg="#0D182E", highlightbackground=Colors.BORDER, highlightthickness=1, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(card, bg="#0D182E")
        hdr.pack(fill="x", pady=(0, 8))

        tk.Label(hdr, text="📖 학급별 수업 진도 기록", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg="#0D182E").pack(side="left")
        self.lbl_progress_count = tk.Label(hdr, text="0/0 완료", font=Fonts.TINY, fg="#050811", bg=Colors.PRIMARY, padx=6, pady=2)
        self.lbl_progress_count.pack(side="right")

        # 학급별 진도 빠른 기록 바
        prog_bar = tk.Frame(card, bg="#091326", padx=8, pady=6, highlightbackground=Colors.BORDER, highlightthickness=1)
        prog_bar.pack(fill="x", pady=(0, 8))

        tk.Label(prog_bar, text="학급:", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#091326").pack(side="left")
        classes_list = [f"{g}-{c}" for g in [1, 2, 3] for c in range(1, 11)]
        self.var_prog_class = tk.StringVar(value="1-7")
        cb_cls = ttk.Combobox(prog_bar, textvariable=self.var_prog_class, values=classes_list, width=5, state="readonly")
        cb_cls.pack(side="left", padx=3)
        cb_cls.bind("<<ComboboxSelected>>", lambda e: self._on_prog_class_changed())

        tk.Label(prog_bar, text="단원:", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#091326").pack(side="left", padx=(4, 2))
        self.entry_prog_unit = tk.Entry(prog_bar, width=12, font=Fonts.TINY, bg="#060A14", fg="#FFFFFF", insertbackground=Colors.PRIMARY)
        self.entry_prog_unit.insert(0, "2. 문학과 삶")
        self.entry_prog_unit.pack(side="left", padx=2, ipady=1)

        tk.Label(prog_bar, text="쪽:", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#091326").pack(side="left", padx=(4, 2))
        self.entry_prog_page = tk.Entry(prog_bar, width=4, font=Fonts.TINY, bg="#060A14", fg="#FFFFFF", insertbackground=Colors.PRIMARY)
        self.entry_prog_page.insert(0, "48")
        self.entry_prog_page.pack(side="left", padx=2, ipady=1)

        btn_save_prog = tk.Button(
            prog_bar,
            text="저장 💾",
            font=Fonts.TINY,
            bg=Colors.PRIMARY,
            fg="#050811",
            relief="flat",
            bd=0,
            padx=6,
            pady=1,
            cursor="hand2",
            command=self._save_quick_class_progress,
        )
        btn_save_prog.pack(side="right")

        self.lbl_class_current_status = tk.Label(card, text="", font=Fonts.TINY, fg=Colors.ACCENT_GLOW, bg="#0D182E", anchor="w")
        self.lbl_class_current_status.pack(fill="x", pady=(0, 6))

        self.progress_items_container = tk.Frame(card, bg="#0D182E")
        self.progress_items_container.pack(fill="x")

        self._on_prog_class_changed()
        self._render_neural_progress()

    def _on_prog_class_changed(self):
        cls_name = self.var_prog_class.get()
        info = LessonProgressManager.get_class_lesson_progress(cls_name)
        curr = info.get("current", {})
        unit = curr.get("unit", "미등록")
        page = curr.get("page", "")
        self.lbl_class_current_status.configure(
            text=f"✦ [{cls_name} 현재 진도] {unit} {page + 'p' if page else ''}"
        )

    def _save_quick_class_progress(self):
        cls_name = self.var_prog_class.get()
        unit = self.entry_prog_unit.get().strip()
        page = self.entry_prog_page.get().strip()
        if not unit:
            messagebox.showwarning("입력 필요", "단원명을 입력하세요.")
            return
        LessonProgressManager.save_class_lesson_progress(cls_name, unit, page, period=1)
        self._on_prog_class_changed()
        self._render_neural_progress()
        messagebox.showinfo("저장 완료", f"[{cls_name}] 수업 진도가 저장되었습니다:\n{unit} {page}p")

    def _render_neural_progress(self):
        for w in self.progress_items_container.winfo_children():
            w.destroy()

        today_lessons = [l for l in self.ts.get_teacher_today(self.selected_teacher) if l.get("subject") and l.get("subject") != "공강"]
        progress_data = LessonProgressManager.load_today_progress()

        done_cnt = 0
        total_cnt = len(today_lessons)

        if not today_lessons:
            tk.Label(self.progress_items_container, text=f"{self.selected_teacher} 선생님의 오늘 담당 수업이 없습니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg="#0D182E", pady=10).pack()
            self.lbl_progress_count.configure(text="수업 없음")
            return

        for item in today_lessons:
            p = item["period"]
            sub = item["subject"]
            cls = item.get("class", "")

            p_info = progress_data.get(str(p), {})
            is_done = p_info.get("done", False)
            note = p_info.get("text", "⚡ 진도 미기록")
            if is_done:
                done_cnt += 1

            row = tk.Frame(self.progress_items_container, bg="#091326", padx=10, pady=6, highlightbackground=Colors.BORDER, highlightthickness=1)
            row.pack(fill="x", pady=2)

            left = tk.Frame(row, bg="#091326")
            left.pack(side="left", fill="x", expand=True)

            tk.Label(left, text=f"{p}교시  {cls} {sub}", font=("Pretendard", 10, "bold"), fg=Colors.TEXT, bg="#091326").pack(anchor="w")
            tk.Label(left, text=note, font=("Pretendard", 9), fg=Colors.SUCCESS if is_done else Colors.TEXT_MUTED, bg="#091326").pack(anchor="w")

            btn = tk.Button(
                row,
                text="완료 ✓" if is_done else "⚡ 기록",
                font=Fonts.TINY,
                bg="#064E3B" if is_done else "#0B2B4C",
                fg=Colors.SUCCESS if is_done else Colors.PRIMARY,
                bd=0,
                padx=8,
                pady=2,
                cursor="hand2",
                command=lambda period=p, class_name=cls, cur_note=note: self._edit_neural_progress(period, class_name, cur_note),
            )
            btn.pack(side="right")

        self.lbl_progress_count.configure(text=f"{done_cnt}/{total_cnt} 완료")

    def _edit_neural_progress(self, period: int, class_name: str, cur_note: str):
        val = simpledialog.askstring("진도 기록", f"{period}교시 [{class_name}] 진도 내용을 입력하세요:", initialvalue="" if "미기록" in cur_note else cur_note, parent=self)
        if val is not None:
            LessonProgressManager.save_period_progress(period, val if val.strip() else "진도 완료", done=bool(val.strip()), class_name=class_name)
            if class_name:
                LessonProgressManager.save_class_lesson_progress(class_name, val.strip(), "", period=period)
            self._render_neural_progress()
            self._on_prog_class_changed()

    # -------------------------------------------------------------------------
    # 위젯 3: 실시간 타임라인 (7~8교시 완벽 확장 & 나이스 학급/교사 연동)
    # -------------------------------------------------------------------------
    def _build_widget_timeline_orbit(self, parent):
        card = tk.Frame(parent, bg="#0D182E", highlightbackground=Colors.BORDER, highlightthickness=1, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(card, bg="#0D182E")
        hdr.pack(fill="x", pady=(0, 8))

        tk.Label(hdr, text="🕒 실시간 타임라인", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg="#0D182E").pack(side="left")

        # 교사 / 학급 토글 버튼
        t_btn_box = tk.Frame(hdr, bg="#070D1A")
        t_btn_box.pack(side="right")

        self.btn_tt_teacher = tk.Button(
            t_btn_box,
            text="교사 시간표",
            font=Fonts.TINY,
            bg=Colors.PRIMARY if self.timetable_view_mode == "teacher" else "#0D182E",
            fg="#050811" if self.timetable_view_mode == "teacher" else Colors.TEXT_MUTED,
            bd=0,
            padx=8,
            pady=2,
            cursor="hand2",
            command=lambda: self._set_tt_mode("teacher"),
        )
        self.btn_tt_teacher.pack(side="left")

        self.btn_tt_class = tk.Button(
            t_btn_box,
            text="나이스 학급",
            font=Fonts.TINY,
            bg=Colors.PRIMARY if self.timetable_view_mode == "class" else "#0D182E",
            fg="#050811" if self.timetable_view_mode == "class" else Colors.TEXT_MUTED,
            bd=0,
            padx=8,
            pady=2,
            cursor="hand2",
            command=lambda: self._set_tt_mode("class"),
        )
        self.btn_tt_class.pack(side="left")

        # 나이스 학급 선택 바 (학급 모드일 때 활성화)
        self.class_picker_bar = tk.Frame(card, bg="#091326", padx=8, pady=4, highlightbackground=Colors.BORDER, highlightthickness=1)
        
        tk.Label(self.class_picker_bar, text="나이스 학급:", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#091326").pack(side="left", padx=4)

        combo_grade = ttk.Combobox(self.class_picker_bar, textvariable=self.var_grade, values=["1", "2", "3"], width=3, state="readonly")
        combo_grade.pack(side="left", padx=2)
        tk.Label(self.class_picker_bar, text="학년", font=Fonts.TINY, fg=Colors.TEXT, bg="#091326").pack(side="left", padx=(0, 6))

        combo_class = ttk.Combobox(self.class_picker_bar, textvariable=self.var_class, values=[str(i) for i in range(1, 11)], width=3, state="readonly")
        combo_class.pack(side="left", padx=2)
        tk.Label(self.class_picker_bar, text="반", font=Fonts.TINY, fg=Colors.TEXT, bg="#091326").pack(side="left", padx=(0, 6))

        btn_fetch_tt = tk.Button(
            self.class_picker_bar,
            text="⚡ 나이스 조회",
            font=Fonts.TINY,
            bg=Colors.PRIMARY,
            fg="#050811",
            bd=0,
            padx=8,
            pady=1,
            cursor="hand2",
            command=self._fetch_class_timetable,
        )
        btn_fetch_tt.pack(side="left", padx=4)

        # 기본 모드가 class인 경우 패킹
        if self.timetable_view_mode == "class":
            self.class_picker_bar.pack(fill="x", pady=(0, 6))

        self.today_tt_list = tk.Frame(card, bg="#0D182E")
        self.today_tt_list.pack(fill="x", pady=(6, 0))

        self._render_timeline_orbit()

    def _set_tt_mode(self, mode: str):
        self.timetable_view_mode = mode
        self.btn_tt_teacher.configure(
            bg=Colors.PRIMARY if mode == "teacher" else "#0D182E",
            fg="#050811" if mode == "teacher" else Colors.TEXT_MUTED,
        )
        self.btn_tt_class.configure(
            bg=Colors.PRIMARY if mode == "class" else "#0D182E",
            fg="#050811" if mode == "class" else Colors.TEXT_MUTED,
        )
        if mode == "class":
            self.class_picker_bar.pack(fill="x", pady=(0, 6), before=self.today_tt_list)
            self._fetch_class_timetable()
        else:
            self.class_picker_bar.pack_forget()
            self._render_timeline_orbit()

    def _fetch_class_timetable(self):
        office = self.cfg.get("office_code", "S10")
        code = self.cfg.get("school_code", "")
        sch_type = self.cfg.get("school_type", "중학교")
        grade = str(self.var_grade.get())
        class_num = str(self.var_class.get())
        today_ymd = datetime.now().strftime("%Y%m%d")

        def _worker(g=grade, c=class_num, ymd=today_ymd):
            tt = neis_api.get_timetable(office, code, sch_type, g, c, ymd, self.cfg.get("neis_api_key", ""))
            self.cached_neis_timetable = tt
            try:
                if self.winfo_exists():
                    self.after(0, self._render_timeline_orbit)
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def _render_timeline_orbit(self):
        for w in self.today_tt_list.winfo_children():
            w.destroy()

        if self.timetable_view_mode == "class":
            grade = self.var_grade.get()
            c_num = self.var_class.get()
            target_class_str = f"{grade}-{c_num}"
            today_weekday = datetime.now().weekday()
            day_kr = DAYS[today_weekday] if today_weekday < 5 else "월"

            tk.Label(self.today_tt_list, text=f"✦ [NEIS 실시간 나이스 연동] {grade}학년 {c_num}반 오늘 시간표 (1~7교시 전체)", font=Fonts.TINY, fg=Colors.ACCENT_GLOW, bg="#0D182E").pack(anchor="w", pady=(0, 4))

            # 나이스 API 데이터 맵 (period -> subject)
            neis_map = {}
            for item in self.cached_neis_timetable:
                p_str = str(item.get("period", "")).strip()
                if p_str.isdigit():
                    neis_map[int(p_str)] = item.get("subject", "").strip()

            # 엑셀 전체 시간표에서 해당 학급의 오늘 수업 검색 (보강용)
            excel_class_map = {}
            for t_name in self.ts.get_all_teacher_names():
                t_lessons = self.ts.get_teacher_weekly(t_name).get(day_kr, [])
                for l in t_lessons:
                    l_cls = l.get("class", "").strip()
                    if l_cls == target_class_str or l_cls == f"{grade}학년 {c_num}반":
                        p_val = l.get("period", 0)
                        if p_val > 0:
                            excel_class_map[p_val] = f"{l.get('subject', '')} ({t_name})"

            # 1교시부터 7교시까지 반드시 전체 표시 (5교시 누락 방지)
            for p in range(1, 8):
                sub = neis_map.get(p)
                source_tag = "NEIS"
                if not sub:
                    sub = excel_class_map.get(p)
                    source_tag = "시간표"
                if not sub:
                    if p == 6:
                        sub = "자율·창체활동"
                    elif p == 7:
                        sub = "동아리·학급자치"
                    else:
                        sub = "수업 없음"
                    source_tag = "기본"

                t_time = PERIOD_TIMES.get(p, "")

                row = tk.Frame(self.today_tt_list, bg="#0D182E", pady=2)
                row.pack(fill="x")

                lbl_p = tk.Label(row, text=f"{p}교시", font=("Consolas", 10, "bold"), fg=Colors.PRIMARY, bg="#0D182E", width=5, anchor="w")
                lbl_p.pack(side="left")

                dot_color = Colors.SUCCESS if source_tag == "NEIS" else Colors.ACCENT_GLOW
                tk.Label(row, text="●", font=("Consolas", 8), fg=dot_color, bg="#0D182E").pack(side="left", padx=(0, 4))
                lbl_sub = tk.Label(row, text=sub, font=("Pretendard", 10, "bold"), fg=Colors.TEXT, bg="#0D182E")
                lbl_sub.pack(side="left")

                if t_time:
                    tk.Label(row, text=t_time, font=("Consolas", 9), fg=Colors.TEXT_MUTED, bg="#0D182E").pack(side="right")
        else:
            # 교사 담당 시간표 렌더링 (8교시 지원)
            lessons = self.ts.get_teacher_today(self.selected_teacher)
            tk.Label(self.today_tt_list, text=f"✦ [{self.selected_teacher} 교사] 오늘 1~8교시 수업 타임라인", font=Fonts.TINY, fg=Colors.PRIMARY, bg="#0D182E").pack(anchor="w", pady=(0, 4))

            for item in lessons:
                p = item["period"]
                sub = item.get("subject", "공강")
                cls = item.get("class", "")
                t_time = item.get("time") or PERIOD_TIMES.get(p, "")
                is_free = (not sub or sub == "공강")

                row = tk.Frame(self.today_tt_list, bg="#0D182E", pady=2)
                row.pack(fill="x")

                lbl_p = tk.Label(row, text=f"{p}교시", font=("Consolas", 10, "bold"), fg=Colors.ACCENT_GLOW, bg="#0D182E", width=5, anchor="w")
                lbl_p.pack(side="left")

                if is_free:
                    tk.Label(row, text="공강", font=("Pretendard", 9), fg=Colors.TEXT_PLACEHOLDER, bg="#0D182E").pack(side="left", padx=6)
                else:
                    dot = tk.Label(row, text="✦", font=("Consolas", 9), fg=Colors.PRIMARY, bg="#0D182E")
                    dot.pack(side="left", padx=(0, 4))
                    lbl_sub = tk.Label(row, text=sub, font=("Pretendard", 10, "bold"), fg=Colors.TEXT, bg="#0D182E")
                    lbl_sub.pack(side="left")

                    if cls:
                        tk.Label(row, text=cls, font=("Pretendard", 9), fg=Colors.TEXT_MUTED, bg="#0D182E").pack(side="left", padx=8)

                tk.Label(row, text=t_time, font=("Consolas", 9), fg=Colors.TEXT_MUTED, bg="#0D182E").pack(side="right")

    # -------------------------------------------------------------------------
    # 위젯 4: 하이퍼 교실 & 시간표 종합 관리 도구 옥타곤
    # -------------------------------------------------------------------------
    def _build_widget_hyper_tools(self, parent):
        card = tk.Frame(parent, bg="#0D182E", highlightbackground=Colors.BORDER, highlightthickness=1, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(card, bg="#0D182E")
        hdr.pack(fill="x", pady=(0, 8))
        tk.Label(hdr, text="🛠️ 교직 스마트 도구 쿼드런트", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg="#0D182E").pack(side="left")

        tiles_frame = tk.Frame(card, bg="#0D182E")
        tiles_frame.pack(fill="x")
        tiles_frame.columnconfigure(0, weight=1)
        tiles_frame.columnconfigure(1, weight=1)

        tools = [
            ("🪑 3D 홀로그램 자리배치", "#07233B", "#38BDF8", "#0284C7", self._open_seat_dialog),
            ("🎲 퀀텀 룰렛 발표자추첨", "#1D1036", "#C084FC", "#9333EA", self._open_random_dialog),
            ("⏱️ HUD 사이버 타이머", "#082B1E", "#34D399", "#059669", self._open_timer_dialog),
            ("🤓 비주얼 클래스 기호", "#2E2108", "#FBBF24", "#D97706", self._open_activity_dialog),
            ("🔄 수업 시간표 맞교환", "#082E3B", "#00F0FF", "#0099B8", self._open_exchange_dialog),
            ("🤝 협의회 공강 시간추천", "#2C1838", "#E879F9", "#A21CAF", self._open_meeting_dialog),
            ("🏛️ 특별실 사용 예약신청", "#1A2E05", "#A3E635", "#65A30D", self._open_room_dialog),
            ("🔮 옵시디언 지식 그래프", "#0F172A", "#60A5FA", "#2563EB", self._open_obsidian_dialog),
        ]

        for i, (name, bg_c, fg_c, border_c, cmd) in enumerate(tools):
            r = i // 2
            c = i % 2
            btn = tk.Button(
                tiles_frame,
                text=name,
                font=Fonts.CAPTION_BOLD,
                bg=bg_c,
                fg=fg_c,
                activebackground=bg_c,
                activeforeground="#FFFFFF",
                bd=0,
                highlightbackground=border_c,
                highlightthickness=1,
                padx=8,
                pady=9,
                cursor="hand2",
                command=cmd,
            )
            btn.grid(row=r, column=c, padx=3, pady=3, sticky="nsew")

    def _open_seat_dialog(self):
        from .page_teacher_toolkit import launch_standalone_app, _resolve_tool_paths
        paths = _resolve_tool_paths()
        if os.path.exists(paths.get("seating", "")):
            launch_standalone_app(paths["seating"], "모두의 자리뽑기")
            if self.on_navigate_page:
                try:
                    self.on_navigate_page("teacher_toolkit")
                except Exception:
                    pass
        else:
            st_names = [s.get("name", "") for s in student_manager.load_students_data() if s.get("name")]
            ModuSeatArrangerDialog(self, st_names)

    def _open_random_dialog(self):
        from .page_teacher_toolkit import launch_standalone_app, _resolve_tool_paths
        paths = _resolve_tool_paths()
        if os.path.exists(paths.get("roulette", "")):
            launch_standalone_app(paths["roulette"], "모두의 룰렛")
            if self.on_navigate_page:
                try:
                    self.on_navigate_page("teacher_toolkit")
                except Exception:
                    pass
        else:
            st_names = [s.get("name", "") for s in student_manager.load_students_data() if s.get("name")]
            ModuRandomPickerDialog(self, st_names)

    def _open_timer_dialog(self):
        ModuClassTimerDialog(self)

    def _open_activity_dialog(self):
        ModuActivitySymbolDialog(self)

    def _open_exchange_dialog(self):
        TimetableExchangeDialog(self, default_teacher=self.selected_teacher)

    def _open_meeting_dialog(self):
        MeetingTimeFinderDialog(self)

    def _open_room_dialog(self):
        SpecialRoomBookingDialog(self, default_teacher=self.selected_teacher)

    def _open_obsidian_dialog(self):
        top = tk.Toplevel(self)
        top.title("🔮 모두의 메모 - 옵시디언 지식 네트워크 그래프")
        top.geometry("960x680")
        top.minsize(800, 560)
        top.configure(bg="#060A14")
        top.attributes("-topmost", True)
        graph = ObsidianGraphCanvas(top)
        graph.pack(fill="both", expand=True)

    # -------------------------------------------------------------------------
    # 위젯 5: 다가오는 차원 학사일정 레이더 (나이스 실시간 학사일정 완벽 연동)
    # -------------------------------------------------------------------------
    def _build_widget_radar_events(self, parent):
        card = tk.Frame(parent, bg="#0D182E", highlightbackground=Colors.BORDER, highlightthickness=1, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(card, bg="#0D182E")
        hdr.pack(fill="x", pady=(0, 8))
        tk.Label(hdr, text="📅 나이스 학사일정 레이더", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg="#0D182E").pack(side="left")

        btn_all_sch = tk.Button(hdr, text="전체 일정 보기", font=Fonts.TINY, bg="#082A4A", fg=Colors.PRIMARY, bd=0, padx=6, pady=2, cursor="hand2", command=self._open_all_schedule_dialog)
        btn_all_sch.pack(side="right")

        self.events_list_frame = tk.Frame(card, bg="#0D182E")
        self.events_list_frame.pack(fill="x")

        self._render_radar_events()

    def _render_radar_events(self):
        for w in self.events_list_frame.winfo_children():
            w.destroy()

        if not self.cached_academic_events:
            tk.Label(self.events_list_frame, text="나이스 학사일정을 동기화 중입니다...", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg="#0D182E", pady=8).pack()
            return

        today_str = datetime.now().strftime("%Y%m%d")
        upcoming = [e for e in self.cached_academic_events if (e.get("date") or e.get("ymd") or "") >= today_str][:6]

        if not upcoming:
            upcoming = self.cached_academic_events[:6]

        for ev in upcoming:
            ymd = ev.get("date") or ev.get("ymd") or ""
            name = ev.get("name") or ev.get("event_name") or ""
            dday_txt = ev.get("dday", "")

            try:
                dt = datetime.strptime(ymd, "%Y%m%d")
                date_display = dt.strftime("%m/%d (%a)")
            except Exception:
                date_display = ymd

            row = tk.Frame(self.events_list_frame, bg="#0D182E", pady=3)
            row.pack(fill="x")

            tk.Label(row, text="●", font=("Consolas", 8), fg=Colors.PRIMARY, bg="#0D182E").pack(side="left", padx=(0, 4))
            tk.Label(row, text=date_display, font=("Consolas", 9, "bold"), fg=Colors.TEXT_MUTED, bg="#0D182E").pack(side="left")
            tk.Label(row, text=name, font=("Pretendard", 10, "bold"), fg=Colors.TEXT, bg="#0D182E").pack(side="left", padx=8)

            if dday_txt:
                is_imminent = "D-" in dday_txt and dday_txt in ["D-0", "D-1", "D-2", "D-3", "D-DAY"]
                bg_c = "#450A0A" if is_imminent else "#082B4C"
                fg_c = "#F87171" if is_imminent else Colors.PRIMARY
                tk.Label(row, text=f" {dday_txt} ", font=("Consolas", 8, "bold"), fg=fg_c, bg=bg_c, padx=4, pady=1).pack(side="right")

    def _open_all_schedule_dialog(self):
        top = tk.Toplevel(self)
        top.title("📅 나이스 연간 학사일정 전체 조회")
        top.geometry("640x520")
        top.configure(bg="#080E1C")
        top.attributes("-topmost", True)

        hdr = tk.Frame(top, bg="#0C1A30", padx=16, pady=12)
        hdr.pack(fill="x")
        tk.Label(hdr, text=f"📅 {self.cfg.get('school_name', '') or '우리 학교'} 연간 학사일정 전체 목록", font=("Pretendard", 12, "bold"), fg=Colors.PRIMARY, bg="#0C1A30").pack(side="left")

        tree_f = tk.Frame(top, bg="#080E1C", padx=14, pady=10)
        tree_f.pack(fill="both", expand=True)

        cols = ("date", "name", "target", "dday")
        tree = ttk.Treeview(tree_f, columns=cols, show="headings", height=15)
        tree.heading("date", text="일자")
        tree.heading("name", text="행사 / 학사명")
        tree.heading("target", text="대상 학년")
        tree.heading("dday", text="D-Day")

        tree.column("date", width=110, anchor="center")
        tree.column("name", width=260, anchor="w")
        tree.column("target", width=90, anchor="center")
        tree.column("dday", width=80, anchor="center")
        tree.pack(side="left", fill="both", expand=True)

        sb = ttk.Scrollbar(tree_f, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")

        for ev in self.cached_academic_events:
            ymd = ev.get("date") or ev.get("ymd") or ""
            name = ev.get("name") or ev.get("event_name") or ""
            try:
                dt = datetime.strptime(ymd, "%Y%m%d")
                d_str = dt.strftime("%Y-%m-%d (%a)")
            except Exception:
                d_str = ymd

            tree.insert("", "end", values=(d_str, name, ev.get("target_grade", "전교생"), ev.get("dday", "")))

    # -------------------------------------------------------------------------
    # 위젯 6: 오늘 할 일 미션 체크리스트
    # -------------------------------------------------------------------------
    def _build_widget_mission_todos(self, parent):
        card = tk.Frame(parent, bg="#0D182E", highlightbackground=Colors.BORDER, highlightthickness=1, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(card, bg="#0D182E")
        hdr.pack(fill="x", pady=(0, 8))

        tk.Label(hdr, text="✅ 오늘 할 일 미션", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg="#0D182E").pack(side="left")
        self.lbl_todo_summary = tk.Label(hdr, text="0/0 완료", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#0D182E")
        self.lbl_todo_summary.pack(side="right")

        add_bar = tk.Frame(card, bg="#091326", padx=6, pady=4, highlightbackground=Colors.BORDER, highlightthickness=1)
        add_bar.pack(fill="x", pady=(0, 6))

        self.entry_todo = tk.Entry(add_bar, font=Fonts.CAPTION, bg="#060A14", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="flat")
        self.entry_todo.pack(side="left", fill="x", expand=True, padx=4, ipady=2)
        self.entry_todo.bind("<Return>", lambda e: self._add_todo())

        btn_add = tk.Button(add_bar, text="추가 +", font=Fonts.TINY, bg=Colors.PRIMARY, fg="#050811", bd=0, padx=8, pady=2, cursor="hand2", command=self._add_todo)
        btn_add.pack(side="right")

        self.todos_container = tk.Frame(card, bg="#0D182E")
        self.todos_container.pack(fill="x")

        self._render_mission_todos()

    def _render_mission_todos(self):
        for w in self.todos_container.winfo_children():
            w.destroy()

        todos = calendar_manager.get_todos()
        done_cnt = sum(1 for t in todos if t.get("done"))
        total_cnt = len(todos)

        self.lbl_todo_summary.configure(text=f"{done_cnt}/{total_cnt} 완료")

        if not todos:
            tk.Label(self.todos_container, text="등록된 할 일이 없습니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg="#0D182E", pady=6).pack()
            return

        for t in todos[:5]:
            t_id = t.get("id", "")
            title = t.get("title", "")
            is_done = t.get("done", False)

            row = tk.Frame(self.todos_container, bg="#0D182E", pady=2)
            row.pack(fill="x")

            chk_txt = "☑" if is_done else "☐"
            chk_fg = Colors.SUCCESS if is_done else Colors.TEXT_MUTED
            chk_btn = tk.Label(row, text=chk_txt, font=("Consolas", 12), fg=chk_fg, bg="#0D182E", cursor="hand2")
            chk_btn.pack(side="left", padx=(0, 6))
            chk_btn.bind("<Button-1>", lambda e, tid=t_id, d=is_done: self._toggle_todo(tid, not d))

            txt_fg = Colors.TEXT_MUTED if is_done else Colors.TEXT
            lbl_title = tk.Label(row, text=title, font=Fonts.CAPTION, fg=txt_fg, bg="#0D182E", cursor="hand2")
            lbl_title.pack(side="left", fill="x", expand=True, anchor="w")
            lbl_title.bind("<Button-1>", lambda e, tid=t_id, d=is_done: self._toggle_todo(tid, not d))

            btn_del = tk.Label(row, text="×", font=("Consolas", 10), fg=Colors.TEXT_PLACEHOLDER, bg="#0D182E", cursor="hand2")
            btn_del.pack(side="right", padx=2)
            btn_del.bind("<Button-1>", lambda e, tid=t_id: self._delete_todo(tid))

    def _add_todo(self):
        text = self.entry_todo.get().strip()
        if text:
            calendar_manager.add_todo(text)
            self.entry_todo.delete(0, "end")
            self._render_mission_todos()

    def _toggle_todo(self, todo_id: str, done: bool):
        calendar_manager.toggle_todo(todo_id, done)
        self._render_mission_todos()

    def _delete_todo(self, todo_id: str):
        calendar_manager.delete_todo(todo_id)
        self._render_mission_todos()

    # -------------------------------------------------------------------------
    # 위젯 7: 나이스 실시간 바이탈 급식 식단 (날짜 이동 & 주간 식단표 완벽 연동)
    # -------------------------------------------------------------------------
    def _build_widget_vital_meals(self, parent):
        card = tk.Frame(parent, bg="#0D182E", highlightbackground=Colors.BORDER, highlightthickness=1, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(card, bg="#0D182E")
        hdr.pack(fill="x", pady=(0, 6))

        tk.Label(hdr, text="🥗 나이스 실시간 급식 식단", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg="#0D182E").pack(side="left")

        btn_weekly_meal = tk.Button(hdr, text="주간 식단표", font=Fonts.TINY, bg="#082A4A", fg=Colors.PRIMARY, bd=0, padx=6, pady=2, cursor="hand2", command=self._open_weekly_meals_dialog)
        btn_weekly_meal.pack(side="right")

        # 날짜 내비게이션 바
        nav_bar = tk.Frame(card, bg="#091326", padx=8, pady=4, highlightbackground=Colors.BORDER, highlightthickness=1)
        nav_bar.pack(fill="x", pady=(0, 6))

        btn_prev = tk.Button(nav_bar, text="◀ 이전날", font=Fonts.TINY, bg="#0D182E", fg=Colors.TEXT_MUTED, bd=0, padx=6, pady=1, cursor="hand2", command=lambda: self._change_meal_day(-1))
        btn_prev.pack(side="left")

        self.lbl_meal_curr_date = tk.Label(nav_bar, text="", font=("Pretendard", 9, "bold"), fg=Colors.ACCENT_GLOW, bg="#091326")
        self.lbl_meal_curr_date.pack(side="left", expand=True)

        btn_today = tk.Button(nav_bar, text="오늘", font=Fonts.TINY, bg="#0B2B4C", fg=Colors.PRIMARY, bd=0, padx=6, pady=1, cursor="hand2", command=self._reset_meal_today)
        btn_today.pack(side="left", padx=4)

        btn_next = tk.Button(nav_bar, text="다음날 ▶", font=Fonts.TINY, bg="#0D182E", fg=Colors.TEXT_MUTED, bd=0, padx=6, pady=1, cursor="hand2", command=lambda: self._change_meal_day(1))
        btn_next.pack(side="right")

        self.lbl_meal_cal = tk.Label(card, text="칼로리: 계산 중...", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#0D182E", anchor="w")
        self.lbl_meal_cal.pack(fill="x", pady=(0, 4))

        self.meal_content_frame = tk.Frame(card, bg="#091326", padx=10, pady=8, highlightbackground=Colors.BORDER, highlightthickness=1)
        self.meal_content_frame.pack(fill="x")

        self._render_vital_meals()

    def _change_meal_day(self, delta_days: int):
        self.meal_date += timedelta(days=delta_days)
        self._fetch_meal_data_async()

    def _reset_meal_today(self):
        self.meal_date = datetime.now()
        self._fetch_meal_data_async()

    def _fetch_meal_data_async(self):
        office = self.cfg.get("office_code", "S10")
        code = self.cfg.get("school_code", "")
        ymd = self.meal_date.strftime("%Y%m%d")

        def _worker():
            data = neis_api.get_meal_diet(office, code, ymd, self.cfg.get("neis_api_key", ""))
            self.cached_meal_data = data
            try:
                if self.winfo_exists():
                    self.after(0, self._render_vital_meals)
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def _render_vital_meals(self):
        for w in self.meal_content_frame.winfo_children():
            w.destroy()

        day_kr = DAYS[self.meal_date.weekday()] if self.meal_date.weekday() < 5 else ("토" if self.meal_date.weekday() == 5 else "일")
        self.lbl_meal_curr_date.configure(text=f"{self.meal_date.strftime('%m/%d')} ({day_kr})")

        cal_str = self.cached_meal_data.get("cal_info") or self.cached_meal_data.get("calorie") or ""
        self.lbl_meal_cal.configure(text=f"✦ {cal_str if cal_str else '칼로리 정보 없음'}")

        dishes = self.cached_meal_data.get("dishes") or self.cached_meal_data.get("menu_list") or []
        if not dishes and self.cached_meal_data.get("lunch") and "오늘 등록된" not in self.cached_meal_data.get("lunch", ""):
            dishes = [line.strip() for line in self.cached_meal_data.get("lunch", "").splitlines() if line.strip()]

        if not dishes:
            tk.Label(self.meal_content_frame, text="해당 일자의 급식 식단 정보가 등록되어 있지 않습니다.\n(주말, 공휴일 또는 방학)", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg="#091326", pady=10).pack()
            return

        for dish in dishes:
            row = tk.Frame(self.meal_content_frame, bg="#091326", pady=2)
            row.pack(fill="x")
            tk.Label(row, text="·", font=("Consolas", 12, "bold"), fg=Colors.PRIMARY, bg="#091326").pack(side="left", padx=(0, 6))
            tk.Label(row, text=dish, font=("Pretendard", 10), fg=Colors.TEXT, bg="#091326").pack(side="left")

    def _open_weekly_meals_dialog(self):
        top = tk.Toplevel(self)
        top.title("🥗 나이스 이번 주 주간 급식 식단표")
        top.geometry("820x560")
        top.configure(bg="#080E1C")
        top.attributes("-topmost", True)

        hdr = tk.Frame(top, bg="#0C1A30", padx=16, pady=12)
        hdr.pack(fill="x")
        tk.Label(hdr, text="🥗 이번 주 전교생 급식 식단표", font=("Pretendard", 14, "bold"), fg=Colors.PRIMARY, bg="#0C1A30").pack(side="left")

        matrix_frame = tk.Frame(top, bg="#080E1C", padx=12, pady=12)
        matrix_frame.pack(fill="both", expand=True)

        for c in range(5):
            matrix_frame.columnconfigure(c, weight=1, minsize=140)

        office = self.cfg.get("office_code", "S10")
        code = self.cfg.get("school_code", "")
        mon = self.meal_date - timedelta(days=self.meal_date.weekday())
        fri = mon + timedelta(days=4)

        loading_lbl = tk.Label(matrix_frame, text="나이스 주간 식단표 불러오는 중...", font=Fonts.BODY, fg=Colors.PRIMARY, bg="#080E1C")
        loading_lbl.pack(pady=40)

        def _worker():
            weekly = neis_api.get_weekly_meal_diet(office, code, mon.strftime("%Y%m%d"), fri.strftime("%Y%m%d"), self.cfg.get("neis_api_key", ""))
            try:
                if top.winfo_exists():
                    top.after(0, lambda: self._render_weekly_matrix_in_dialog(matrix_frame, loading_lbl, weekly, mon))
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def _render_weekly_matrix_in_dialog(self, matrix_frame, loading_lbl, weekly: List[Dict[str, Any]], mon: datetime):
        loading_lbl.destroy()
        for c, day_kr in enumerate(DAYS):
            cur_d = mon + timedelta(days=c)
            ymd = cur_d.strftime("%Y%m%d")
            m_item = next((w for w in weekly if w.get("date") == ymd), None)

            col_card = tk.Frame(matrix_frame, bg="#0D182E", highlightbackground=Colors.BORDER_CYAN if cur_d.date() == date.today() else Colors.BORDER, highlightthickness=1, padx=8, pady=8)
            col_card.grid(row=0, column=c, sticky="nsew", padx=3, pady=3)

            tk.Label(col_card, text=f"{day_kr}요일 ({cur_d.strftime('%m/%d')})", font=("Pretendard", 10, "bold"), fg=Colors.PRIMARY if cur_d.date() == date.today() else Colors.TEXT_MUTED, bg="#0D182E").pack(pady=(0, 6))

            dishes_list = m_item.get("dishes") or m_item.get("menu_list") or [] if m_item else []
            cal_txt = m_item.get("cal_info") or m_item.get("calorie") or "" if m_item else ""
            if dishes_list:
                for dish in dishes_list:
                    tk.Label(col_card, text=dish, font=("Pretendard", 9), fg=Colors.TEXT, bg="#0D182E", wraplength=130, justify="center").pack(pady=1)
                if cal_txt:
                    tk.Label(col_card, text=f"\n{cal_txt}", font=("Consolas", 8), fg=Colors.TEXT_MUTED, bg="#0D182E").pack(side="bottom")
            else:
                tk.Label(col_card, text="식단 미등록", font=Fonts.TINY, fg=Colors.TEXT_PLACEHOLDER, bg="#0D182E", pady=20).pack()

    # -------------------------------------------------------------------------
    # 위젯 8: 실시간 D-Day 카운터
    # -------------------------------------------------------------------------
    def _build_widget_quantum_ddays(self, parent):
        card = tk.Frame(parent, bg="#0D182E", highlightbackground=Colors.BORDER, highlightthickness=1, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(card, bg="#0D182E")
        hdr.pack(fill="x", pady=(0, 6))

        tk.Label(hdr, text="🎯 퀀텀 D-Day 카운터", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg="#0D182E").pack(side="left")

        btn_add = tk.Button(hdr, text="+ 추가", font=Fonts.TINY, bg="#0B2B4C", fg=Colors.PRIMARY, bd=0, padx=6, pady=2, cursor="hand2", command=self._add_dday_dialog)
        btn_add.pack(side="right")

        self.ddays_container = tk.Frame(card, bg="#0D182E")
        self.ddays_container.pack(fill="x")

        self._render_quantum_ddays()

    def _render_quantum_ddays(self):
        for w in self.ddays_container.winfo_children():
            w.destroy()

        ddays = DDayManager.load_ddays()
        if not ddays:
            tk.Label(self.ddays_container, text="등록된 D-Day 일정이 없습니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg="#0D182E", pady=6).pack()
            return

        for item in ddays[:4]:
            d_id = item.get("id", "")
            title = item.get("title", "")
            target_d = item.get("target_date", "")
            d_text = item.get("dday_text", "")
            d_num = item.get("dday_num", 999)

            row = tk.Frame(self.ddays_container, bg="#091326", padx=10, pady=7, highlightbackground=Colors.BORDER, highlightthickness=1)
            row.pack(fill="x", pady=2)

            left = tk.Frame(row, bg="#091326")
            left.pack(side="left", fill="x", expand=True)

            tk.Label(left, text=title, font=("Pretendard", 10, "bold"), fg=Colors.TEXT, bg="#091326").pack(anchor="w")
            tk.Label(left, text=target_d, font=("Consolas", 8), fg=Colors.TEXT_MUTED, bg="#091326").pack(anchor="w")

            badge_bg = "#450A0A" if d_num <= 3 else "#0C2340"
            badge_fg = "#F87171" if d_num <= 3 else Colors.PRIMARY

            lbl_badge = tk.Label(row, text=f" {d_text} ", font=("Consolas", 10, "bold"), fg=badge_fg, bg=badge_bg, padx=6, pady=2)
            lbl_badge.pack(side="right", padx=(4, 0))

            btn_del = tk.Label(row, text="×", font=("Consolas", 10), fg=Colors.TEXT_PLACEHOLDER, bg="#091326", cursor="hand2")
            btn_del.pack(side="right", padx=2)
            btn_del.bind("<Button-1>", lambda e, did=d_id: self._delete_dday(did))

    def _add_dday_dialog(self):
        title = simpledialog.askstring("D-Day 추가", "D-Day 일정명을 입력하세요 (예: 1학기 지필평가):", parent=self)
        if not title:
            return
        dt_str = simpledialog.askstring("D-Day 일자", "목표 일자를 입력하세요 (YYYY-MM-DD):", initialvalue=(date.today() + timedelta(days=30)).strftime("%Y-%m-%d"), parent=self)
        if dt_str:
            DDayManager.add_dday(title, dt_str)
            self._render_quantum_ddays()

    def _delete_dday(self, dday_id: str):
        DDayManager.delete_dday(dday_id)
        self._render_quantum_ddays()

    # -------------------------------------------------------------------------
    # 위젯 9: 감성 글래스 포스트잇 메모
    # -------------------------------------------------------------------------
    def _build_widget_glass_notes(self, parent):
        card = tk.Frame(parent, bg="#0D182E", highlightbackground=Colors.BORDER, highlightthickness=1, padx=14, pady=12)
        card.pack(fill="x", pady=(0, 12))

        hdr = tk.Frame(card, bg="#0D182E")
        hdr.pack(fill="x", pady=(0, 6))

        tk.Label(hdr, text="📝 감성 글래스 포스트잇", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg="#0D182E").pack(side="left")

        btn_add = tk.Button(hdr, text="+ 메모", font=Fonts.TINY, bg="#0B2B4C", fg=Colors.PRIMARY, bd=0, padx=6, pady=2, cursor="hand2", command=self._add_glass_note_dialog)
        btn_add.pack(side="right")

        self.notes_container = tk.Frame(card, bg="#0D182E")
        self.notes_container.pack(fill="x")

        self._render_glass_notes()

    def _render_glass_notes(self):
        for w in self.notes_container.winfo_children():
            w.destroy()

        notes = PostItManager.load_postits()
        if not notes:
            tk.Label(self.notes_container, text="저장된 포스트잇 메모가 없습니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg="#0D182E", pady=6).pack()
            return

        for item in notes[:4]:
            n_id = item.get("id", "")
            content = item.get("content", "")
            col = item.get("color", "yellow")

            if col == "cyan":
                p_bg, p_fg, border_c = "#05263B", "#38BDF8", "#0284C7"
            elif col == "pink":
                p_bg, p_fg, border_c = "#34081E", "#F472B6", "#DB2777"
            elif col == "green":
                p_bg, p_fg, border_c = "#062B1D", "#4ADE80", "#16A34A"
            else:  # yellow
                p_bg, p_fg, border_c = "#2B2207", "#FCD34D", "#D97706"

            card = tk.Frame(self.notes_container, bg=p_bg, highlightbackground=border_c, highlightthickness=1, padx=8, pady=6)
            card.pack(fill="x", pady=2)

            tk.Label(card, text=content, font=("Pretendard", 9), fg=p_fg, bg=p_bg, wraplength=300, justify="left").pack(side="left", fill="x", expand=True)

            btn_del = tk.Label(card, text="×", font=("Consolas", 10), fg=p_fg, bg=p_bg, cursor="hand2")
            btn_del.pack(side="right", padx=2)
            btn_del.bind("<Button-1>", lambda e, nid=n_id: self._delete_glass_note(nid))

    def _add_glass_note_dialog(self):
        text = simpledialog.askstring("포스트잇 추가", "메모할 내용을 입력하세요 (예: #학사 오후 3시 부서 협의회):", parent=self)
        if text:
            color = random.choice(["cyan", "pink", "green", "yellow"])
            PostItManager.add_postit(text, color)
            self._render_glass_notes()

    def _delete_glass_note(self, note_id: str):
        PostItManager.delete_postit(note_id)
        self._render_glass_notes()

    # =========================================================================
    # 나이스 전 데이터 비동기 일괄 동기화
    # =========================================================================
    def _fetch_all_neis_data_async(self):
        office = self.cfg.get("office_code", "S10")
        code = self.cfg.get("school_code", "")
        sch_type = self.cfg.get("school_type", "중학교")
        key = self.cfg.get("neis_api_key", "")
        grade = str(self.var_grade.get()) if hasattr(self, "var_grade") else "1"
        c_num = str(self.var_class.get()) if hasattr(self, "var_class") else "7"
        ymd = self.meal_date.strftime("%Y%m%d")

        def _worker():
            meal = neis_api.get_meal_diet(office, code, ymd, key)
            tt = neis_api.get_timetable(office, code, sch_type, grade, c_num, ymd, key)

            now_dt = datetime.now()
            school_year = now_dt.year if now_dt.month >= 3 else now_dt.year - 1
            start_ymd = f"{school_year}0301"
            end_ymd = f"{school_year + 1}0228"
            events = neis_api.get_academic_schedule(office, code, start_ymd, end_ymd, key)

            self.cached_meal_data = meal
            self.cached_neis_timetable = tt
            self.cached_academic_events = events

            try:
                if self.winfo_exists():
                    self.after(0, self._on_sync_finished)
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def _on_sync_finished(self):
        self._render_vital_meals()
        self._render_timeline_orbit()
        self._render_radar_events()
        self.badge_sync.configure(text=" NEIS LIVE ✦ ", bg=Colors.SUCCESS)

    def _upload_nice_excel(self):
        """나이스 전교사 시간표 엑셀/CSV 업로드 처리"""
        fp = filedialog.askopenfilename(
            title="나이스 전교사 시간표 엑셀 또는 CSV 파일 선택",
            filetypes=[
                ("나이스 시간표 파일", "*.xlsx *.csv"),
                ("Excel 통합문서", "*.xlsx"),
                ("CSV 파일", "*.csv"),
                ("모든 파일", "*.*"),
            ],
        )
        if not fp:
            return

        success = self.ts.load_timetable_file(fp)
        if success:
            teachers = self.ts.get_all_teacher_names()
            if hasattr(self, "cb_teacher"):
                self.cb_teacher["values"] = teachers

            if self.selected_teacher not in teachers and teachers:
                self.selected_teacher = "박창순" if "박창순" in teachers else teachers[0]
                self.var_teacher.set(self.selected_teacher)

            self._render_weekly_matrix()
            self._render_timeline_orbit()
            self._render_neural_progress()

            messagebox.showinfo(
                "업로드 성공",
                f"나이스 전교사 시간표 ({len(teachers)}명)가 성공적으로 인식되었습니다!\n"
                f"선택 교사: {self.selected_teacher} 선생님의 주간/오늘 시간표가 대시보드에 즉시 반영되었습니다.",
            )
        else:
            messagebox.showerror(
                "인식 실패",
                "시간표 형식을 인식할 수 없습니다.\n나이스에서 다운로드한 전교사 시간표 원본 파일을 선택하세요.",
            )

    def refresh_all(self):
        self._render_weekly_matrix()
        self._render_neural_progress()
        self._render_timeline_orbit()
        self._render_vital_meals()
        self._render_radar_events()
        self._render_mission_todos()
        self._render_quantum_ddays()
        self._render_glass_notes()
