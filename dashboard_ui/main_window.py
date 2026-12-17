# -*- coding: utf-8 -*-
"""메인 대시보드 UI (main_window.py)
- 에듀파인 & 나이스 스마트 데스크톱 통합 대시보드 (v3.0 교직 AI 비서)
- 기개발 키트(neis-automation-kit) 연동 버그 완벽 수정:
  1) 복무 신청 시 --contact(비상 연락처) 필수 전달 및 자동 동기화
  2) 월마감 시 --force 옵션 지원 및 TargetClosedError 안전 예외 처리
- 사용자 요청 3대 핵심 신규 기능 탑재:
  1) ① 📑 에듀파인 수신공문 AI 3줄 요약 & 마감기한 D-day 봇
  2) ⑤ 📊 학급/학년 배정 예산 실시간 잔액 모니터링 (집행률 차트)
  3) ④ 🩺 학생 상담 일지 & 위기 징후 케어 타임라인 (안정/관심/집중케어 진단 배지)
"""
import json
import os
import re
import sys
import threading
import time
import tkinter as tk
from datetime import datetime, date, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Dict, Any, List, Optional

try:
    from PIL import Image, ImageDraw
    import pystray
    HAVE_PYSTRAY = True
except Exception:
    HAVE_PYSTRAY = False

# 모듈 경로 연결
HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dashboard_core import (
    automation_launcher,
    bokbut_manager,
    budget_manager,
    calendar_manager,
    classroom_tools,
    config_manager,
    counseling_manager,
    credential_manager,
    doc_summarizer,
    document_assistant,
    gemini_client,
    gmail_sender,
    google_integration,
    memo_manager,
    neis_api,
    student_manager,
)
from .design_tokens import Colors, Fonts, Spacing
from .modu_briefing_view import ModuJarvisBriefingView
from .obsidian_graph import ObsidianGraphCanvas
from .modu_timetable_dialogs import (
    TimetableExchangeDialog,
    MeetingTimeFinderDialog,
    SpecialRoomBookingDialog,
)
from dashboard_core.timetable_system import (
    get_timetable_system,
    DAYS,
    PERIOD_TIMES,
    SPECIAL_ROOM_LIST,
)
from .components import (
    CardFrame,
    PrimaryButton,
    SecondaryButton,
    GhostButton,
    KpiCard,
    ToastNotification,
    EmptyState,
    ChipGroup,
)
from .page_pdf_toolkit import PagePdfToolkit
from .page_hwp_automation import PageHwpAutomation
from .page_teacher_toolkit import PageTeacherToolkit
from .page_hakffice import PageHakffice


def mask_name(name: str) -> str:
    """학생 및 교사 이름 프라이버시 마스킹 (예: 홍길동 -> 홍*동, 이산 -> 이*)"""
    if not name:
        return ""
    name = str(name).strip()
    if len(name) <= 1:
        return name
    if len(name) == 2:
        return name[0] + "*"
    return name[0] + "*" * (len(name) - 2) + name[-1]


class StudentRecordsModal(tk.Toplevel):
    """학생 생기부 및 상담/관찰 누가기록 전체보기 팝업 모달"""
    def __init__(self, master, student: dict, privacy_mode: bool = False):
        super().__init__(master)
        self.student = student
        self.privacy_mode = privacy_mode
        s_name = mask_name(student.get("name", "학생")) if privacy_mode else student.get("name", "학생")
        num = student.get("num", "")
        self.title(f"[{num}번 {s_name}] 학생 생기부 누가기록 종합 대장")
        self.geometry("680x760")
        self.configure(bg=Colors.BG)
        self.attributes("-topmost", True)
        self._build_ui()

    def _build_ui(self):
        s = self.student
        num = s.get("num", "")
        s_name = mask_name(s.get("name", "")) if self.privacy_mode else s.get("name", "")
        gender = s.get("gender", "")
        role = s.get("role", "")
        grade = s.get("grade", "1")
        c_num = s.get("class_num", "1")

        header = tk.Frame(self, bg="#0C2340", padx=16, pady=12)
        header.pack(fill="x")
        tk.Label(header, text=f"👤 {grade}학년 {c_num}반 {num}번 {s_name} ({gender}) - {role}", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg="#0C2340").pack(side="left")
        GhostButton(header, text="✕ 닫기", command=self.destroy).pack(side="right")

        content = tk.Frame(self, bg=Colors.BG, padx=14, pady=12)
        content.pack(fill="both", expand=True)

        txt = tk.Text(content, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", relief="solid", bd=1, padx=12, pady=12, wrap="word")
        txt.pack(fill="both", expand=True, pady=(0, 10))

        # 데이터 구성
        body = []
        body.append("=" * 60)
        body.append(f"  [학생 기본 정보] {grade}학년 {c_num}반 {num}번 {s_name} | 성별: {gender} | 특징: {role}")
        body.append("=" * 60 + "\n")

        # 1. 일상 관찰 기록 및 특기 키워드
        memo = s.get("memos", "").strip() or "등록된 일상 관찰 기록이 없습니다."
        body.append("📌 [1. 일상 관찰 기록 및 특기 키워드]")
        body.append(f"{memo}\n")

        # 2. 생기부 작성 문안 (영역별)
        body.append("📌 [2. 영역별 생기부 작성 문안]")
        records = s.get("generated_records", {})
        cats = ["행동특성 및 종합의견", "교과 세부능력 및 특기사항", "자율활동", "동아리활동", "진로활동"]
        for cat in cats:
            val = records.get(cat, {})
            text_val = val.get("text", "") if isinstance(val, dict) else str(val)
            if not text_val.strip():
                text_val = "(작성된 문안 없음)"
            body.append(f"  ■ {cat}:\n  {text_val}\n")

        # 3. 상담 일지 & 위기 징후 케어 내역
        logs = counseling_manager.get_logs_for_student(num)
        body.append(f"📌 [3. 상담 일지 및 위기 징후 케어 기록 (총 {len(logs)}건)]")
        if logs:
            for l in logs:
                body.append(f"  • [{l.get('date', '')} | {l.get('category', '')}] {l.get('summary', '')}")
                if l.get("action"):
                    body.append(f"    └ 조치사항: {l.get('action')}")
        else:
            body.append("  (기록된 상담 일지가 없습니다.)")

        full_text = "\n".join(body)
        txt.insert("1.0", full_text)
        txt.configure(state="disabled")

        # 하단 액션
        btn_bar = tk.Frame(self, bg=Colors.BG, padx=14, pady=8)
        btn_bar.pack(fill="x")

        def _copy():
            self.clipboard_clear()
            self.clipboard_append(full_text)
            ToastNotification.show(self, f"{s_name} 학생의 누가기록 전체가 클립보드에 복사되었습니다!")

        PrimaryButton(btn_bar, text="📋 전체 누가기록 클립보드 복사", command=_copy).pack(side="left")
        SecondaryButton(btn_bar, text="닫기", command=self.destroy).pack(side="right")


class EduFineSmartDashboard(tk.Tk):
    """교사용 올인원 업무 포털 & AI 비서 데스크톱 메인 애플리케이션"""

    def __init__(self):
        super().__init__()
        self.cfg = config_manager.load_config()
        self.students = student_manager.load_students_data()
        self.selected_student_id = None
        self.is_full_mode = self.cfg.get("widget_mode", "mini") == "dashboard"
        self.cached_schedule = []
        self.sidebar_expanded = True
        self.privacy_mode = self.cfg.get("privacy_mode", False)
        self.current_page_id = "briefing"
        self.last_summarized_doc = None
        self.is_minibar_mode = False
        self.saved_full_geometry = "1260x860+30+20"
        self.bokbut_engine = bokbut_manager.BokbutEngine()
        self.ssampin_tab = "all"
        self.ssampin_motto = self.cfg.get("ssampin_motto", "오늘 하루도 파이팅!")
        self.class_timer_running = False
        self.class_timer_seconds = 0
        self.current_memo_id = None

        # 윈도우 기본 설정 (불투명 솔리드 배경 적용으로 비침 현상 완전 제거)
        self.title("모두의 대시보드 - 교직 AI 비서 (JARVIS Core)")
        self.configure(bg=Colors.BG)
        self.minsize(Spacing.MIN_WINDOW_WIDTH, Spacing.MIN_WINDOW_HEIGHT)
        self.attributes("-topmost", self.cfg.get("always_on_top", True))
        try:
            self.attributes("-alpha", 1.0)
        except Exception:
            pass

        # 크기 및 위치 복원
        geom = self.cfg.get("geometry_full" if self.is_full_mode else "geometry_mini", "1260x860+30+20")
        self.geometry(geom)

        self._init_styles()
        self._build_main_layout()
        self._bind_global_shortcuts()
        self._load_initial_data()

        self.tray_icon = None
        self._init_tray_icon()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _init_styles(self):
        """ttk 위젯 모던 플랫 스타일 정의 및 입력창/드롭다운 가독성 고대비 전역 설정"""
        style = ttk.Style()
        style.theme_use("clam")

        # 1. 드롭다운 펼침 리스트박스(Popdown Listbox) 고대비 색상 (회색/흰색 뭉개짐 원천 차단)
        for pattern in ("*TCombobox*Listbox", "*Combobox*Listbox"):
            self.option_add(f"{pattern}.background", "#070D1A")
            self.option_add(f"{pattern}.foreground", "#FFFFFF")
            self.option_add(f"{pattern}.selectBackground", "#00F0FF")
            self.option_add(f"{pattern}.selectForeground", "#050811")
            self.option_add(f"{pattern}.font", Fonts.CAPTION)

        # 2. 모든 tk.Entry, tk.Text, tk.Spinbox 전역 고대비 색상 및 네온 시안 커서 설정
        self.option_add("*Entry.background", "#070D1A")
        self.option_add("*Entry.foreground", "#FFFFFF")
        self.option_add("*Entry.insertBackground", "#00F0FF")
        self.option_add("*Entry.selectBackground", "#00F0FF")
        self.option_add("*Entry.selectForeground", "#050811")
        self.option_add("*Entry.relief", "solid")
        self.option_add("*Entry.borderWidth", 1)

        self.option_add("*Text.background", "#070D1A")
        self.option_add("*Text.foreground", "#FFFFFF")
        self.option_add("*Text.insertBackground", "#00F0FF")
        self.option_add("*Text.selectBackground", "#00F0FF")
        self.option_add("*Text.selectForeground", "#050811")

        self.option_add("*Spinbox.background", "#070D1A")
        self.option_add("*Spinbox.foreground", "#FFFFFF")
        self.option_add("*Spinbox.insertBackground", "#00F0FF")
        self.option_add("*Spinbox.selectBackground", "#00F0FF")
        self.option_add("*Spinbox.selectForeground", "#050811")

        style.configure(
            "Treeview",
            background=Colors.CARD_BG,
            foreground=Colors.TEXT,
            fieldbackground=Colors.CARD_BG,
            font=Fonts.CAPTION,
            rowheight=30,
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            background=Colors.CHIP_BG,
            foreground=Colors.TEXT_MUTED,
            font=Fonts.CAPTION_BOLD,
            borderwidth=0,
            relief="flat",
        )
        style.map(
            "Treeview",
            background=[("selected", Colors.PRIMARY_LIGHT)],
            foreground=[("selected", Colors.PRIMARY)],
        )

        style.configure(
            "TCombobox",
            background="#0C2340",
            fieldbackground="#070D1A",
            foreground="#FFFFFF",
            selectbackground="#00F0FF",
            selectforeground="#050811",
            insertcolor="#00F0FF",
            font=Fonts.CAPTION_BOLD,
            padding=5,
            arrowcolor="#00F0FF",
            arrowsize=14,
        )
        style.map(
            "TCombobox",
            fieldbackground=[
                ("readonly", "#070D1A"),
                ("focus", "#0B1A33"),
                ("active", "#0B1A33"),
                ("!disabled", "#070D1A"),
            ],
            foreground=[
                ("readonly", "#FFFFFF"),
                ("focus", "#FFFFFF"),
                ("active", "#FFFFFF"),
                ("!disabled", "#FFFFFF"),
            ],
            background=[
                ("readonly", "#0C2340"),
                ("active", "#15305B"),
                ("!disabled", "#0C2340"),
            ],
            selectbackground=[
                ("focus", "#00F0FF"),
                ("!disabled", "#00F0FF"),
            ],
            selectforeground=[
                ("focus", "#050811"),
                ("!disabled", "#050811"),
            ],
            arrowcolor=[
                ("active", "#FFFFFF"),
                ("!disabled", "#00F0FF"),
            ]
        )

    def _build_main_layout(self):
        """좌측 사이드바 + 상단 슬림 헤더 + 메인 컨텐츠 영역 + 하단 저작자 푸터 구축"""
        self.header_frame = tk.Frame(self, bg=Colors.NAVY, height=Spacing.HEADER_HEIGHT, padx=16, pady=8)
        self.header_frame.pack(side="top", fill="x")
        self.header_border = tk.Frame(self, bg=Colors.BORDER_CYAN, height=1)
        self.header_border.pack(side="top", fill="x")

        self._build_header_contents()

        # 하단 글로벌 푸터 바 (저작자 표시)
        self.footer_bar = tk.Frame(self, bg=Colors.NAVY, height=24, padx=16, pady=4)
        self.footer_bar.pack(side="bottom", fill="x")
        self.footer_border = tk.Frame(self, bg=Colors.NAVY_BORDER, height=1)
        self.footer_border.pack(side="bottom", fill="x")

        tk.Label(
            self.footer_bar,
            text="ⓒ 2026. 창순기획 Co. All rights reserved.",
            font=("Consolas", 8, "bold"),
            fg="#94A3B8",
            bg=Colors.NAVY,
        ).pack(side="right")
        tk.Label(
            self.footer_bar,
            text="모두의 대시보드 v3.5 · NEIS / K-EduFine Integrated AI Assistant",
            font=("Pretendard", 8),
            fg="#64748B",
            bg=Colors.NAVY,
        ).pack(side="left")

        self.body_container = tk.Frame(self, bg=Colors.BG)
        self.body_container.pack(side="top", fill="both", expand=True)

        self.sidebar_frame = tk.Frame(self.body_container, bg=Colors.NAVY, width=Spacing.SIDEBAR_WIDTH)
        self.sidebar_frame.pack(side="left", fill="y")
        self.sidebar_frame.pack_propagate(False)

        self._build_sidebar_contents()

        self.content_area = tk.Frame(self.body_container, bg=Colors.BG, padx=16, pady=16)
        self.content_area.pack(side="left", fill="both", expand=True)

        self.pages: Dict[str, tk.Frame] = {}
        self._build_all_pages()

        self.show_page("briefing")

    # ==========================================
    # 상단 슬림 헤더 구축
    # ==========================================
    def _build_header_contents(self):
        left_box = tk.Frame(self.header_frame, bg=Colors.NAVY)
        left_box.pack(side="left", fill="y")

        self.btn_toggle_sidebar = GhostButton(left_box, text="☰", fg=Colors.PRIMARY, command=self._toggle_sidebar)
        self.btn_toggle_sidebar.pack(side="left", padx=(0, 10))

        title_box = tk.Frame(left_box, bg=Colors.NAVY)
        title_box.pack(side="left")

        self.lbl_page_title = tk.Label(title_box, text="AI비서 브리핑", font=Fonts.TITLE_PAGE, fg=Colors.TEXT_PRIMARY, bg=Colors.NAVY)
        self.lbl_page_title.pack(anchor="w")

        self.lbl_page_breadcrumb = tk.Label(title_box, text="AI비서 대시보드 > AI비서 홈", font=Fonts.TINY, fg=Colors.PRIMARY, bg=Colors.NAVY)
        self.lbl_page_breadcrumb.pack(anchor="w")

        center_box = tk.Frame(self.header_frame, bg=Colors.NAVY)
        center_box.pack(side="left", expand=True)

        status_pill = tk.Frame(center_box, bg="#08172E", highlightbackground=Colors.BORDER_CYAN, highlightthickness=1, padx=12, pady=4)
        status_pill.pack()

        self.lbl_edufine_status = tk.Label(status_pill, text="에듀파인 ● 대기", font=Fonts.TINY, fg=Colors.ACCENT_GLOW, bg="#08172E")
        self.lbl_edufine_status.pack(side="left", padx=5)

        sep1 = tk.Label(status_pill, text="|", font=Fonts.TINY, fg=Colors.BORDER, bg="#08172E")
        sep1.pack(side="left", padx=2)

        self.lbl_neis_status = tk.Label(status_pill, text="나이스 ○ 미로그인", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#08172E")
        self.lbl_neis_status.pack(side="left", padx=5)

        sep2 = tk.Label(status_pill, text="|", font=Fonts.TINY, fg=Colors.BORDER, bg="#08172E")
        sep2.pack(side="left", padx=2)

        self.lbl_gyodetong_status = tk.Label(status_pill, text="교데통 ○ 미로그인", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#08172E")
        self.lbl_gyodetong_status.pack(side="left", padx=5)

        right_box = tk.Frame(self.header_frame, bg=Colors.NAVY)
        right_box.pack(side="right", fill="y")

        self.btn_privacy = SecondaryButton(right_box, text="가리기: OFF", command=self._toggle_privacy_mode)
        self.btn_privacy.pack(side="left", padx=3)

        self.btn_topmost = SecondaryButton(
            right_box,
            text="📌 항상 위" if self.cfg.get("always_on_top", True) else "📌 고정 해제",
            command=self._toggle_topmost,
        )
        self.btn_topmost.pack(side="left", padx=3)

        self.btn_minibar = SecondaryButton(
            right_box,
            text="➖ 미니바",
            command=self._toggle_minibar_mode,
        )
        self.btn_minibar.pack(side="left", padx=3)

        btn_neis_login = PrimaryButton(right_box, text="⚡ 나이스", command=lambda: self._trigger_login("neis", "open"))
        btn_neis_login.pack(side="left", padx=3)

        btn_edufine_login = PrimaryButton(right_box, text="⚡ 에듀파인", command=lambda: self._trigger_login("edufine", "main"))
        btn_edufine_login.pack(side="left", padx=3)

        btn_gyodetong_login = PrimaryButton(right_box, text="⚡ 교데통", command=lambda: self._trigger_login("gyodetong", "open"))
        btn_gyodetong_login.pack(side="left", padx=3)

    # ==========================================
    # 좌측 사이드바 구축
    # ==========================================
    def _build_sidebar_contents(self):
        brand_box = tk.Frame(self.sidebar_frame, bg=Colors.NAVY, padx=16, pady=14)
        brand_box.pack(fill="x")

        lbl_app = tk.Label(brand_box, text="⌬ 모두의 대시보드", font=("Consolas", 13, "bold"), fg=Colors.PRIMARY, bg=Colors.NAVY)
        lbl_app.pack(anchor="w")

        lbl_sub = tk.Label(brand_box, text="교직 AI 비서 · v3.5", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.NAVY)
        lbl_sub.pack(anchor="w")

        tk.Frame(self.sidebar_frame, bg=Colors.NAVY_BORDER, height=1).pack(fill="x", pady=(0, 6))

        self.nav_buttons: Dict[str, tk.Button] = {}

        menu_structure = [
            ("대시보드", [
                ("briefing", "🏠 홈 대시보드", "Ctrl+1"),
            ]),
            ("나이스 (NEIS)", [
                ("bokmu_chulgyeol", "🏫 복무 · 출결", "Ctrl+2"),
                ("student_ai", "📝 학생 · 생기부", "Ctrl+3"),
            ]),
            ("K-에듀파인", [
                ("approval", "📥 결재 · 문서함", "Ctrl+4"),
                ("document_ai", "📄 기안문 작성", "Ctrl+5"),
                ("punui_budget", "💰 품의 · 예산", "Ctrl+6"),
            ]),
            ("교직 도구", [
                ("bokbut", "⚡ 모두의 복붙", "Ctrl+B"),
                ("memo_mail", "📝 스마트 메모", "Ctrl+7"),
                ("calendar", "📅 학사 캘린더", "Ctrl+8"),
                ("timetable_system", "🕒 시간표 관리", "Ctrl+9"),
            ]),
            ("문서 · 툴킷", [
                ("hakffice", "📑 모두의 학피스", ""),
                ("pdf_toolkit", "📑 PDF 툴킷", ""),
                ("teacher_toolkit", "🪑 교사용 툴킷", ""),
            ]),
            ("설정", [
                ("settings", "⚙️ 환경설정", ""),
                ("evpn_tool", "🌐 원격 EVPN", "Ctrl+0"),
            ]),
        ]

        for group_title, items in menu_structure:
            grp_lbl = tk.Label(self.sidebar_frame, text=group_title, font=Fonts.TINY, fg=Colors.PRIMARY, bg=Colors.NAVY, padx=16, pady=4)
            grp_lbl.pack(anchor="w")

            for page_id, label, shortcut in items:
                b = tk.Button(
                    self.sidebar_frame,
                    text=f"  {label}",
                    font=Fonts.CAPTION_BOLD,
                    fg="#cbd5e1",
                    bg=Colors.NAVY,
                    activebackground=Colors.NAVY_ACTIVE,
                    activeforeground=Colors.TEXT_WHITE,
                    relief="flat",
                    bd=0,
                    anchor="w",
                    padx=14,
                    pady=6,
                    cursor="hand2",
                    command=lambda pid=page_id: self.show_page(pid),
                )
                b.pack(fill="x", padx=8, pady=1)
                self.nav_buttons[page_id] = b

        # 사이드바 하단 저작자 표시 & 인증서
        footer_sidebar = tk.Label(
            self.sidebar_frame,
            text="ⓒ 2026. 창순기획 Co.\nAll rights reserved.",
            font=("Consolas", 7),
            fg="#475569",
            bg=Colors.NAVY,
            pady=4,
            justify="center",
        )
        footer_sidebar.pack(side="bottom", fill="x", pady=(0, 6))

        cert_card = tk.Frame(self.sidebar_frame, bg=Colors.NAVY_HOVER, padx=12, pady=10)
        cert_card.pack(side="bottom", fill="x", padx=10, pady=(0, 4))

        self.lbl_cert_badge = tk.Label(cert_card, text="인증서 확인 중...", font=Fonts.TINY, fg=Colors.TEXT_PLACEHOLDER, bg=Colors.NAVY_HOVER, justify="left", wraplength=180, cursor="hand2")
        self.lbl_cert_badge.pack(anchor="w")
        self.lbl_cert_badge.bind("<Button-1>", lambda e: self.show_page("approval"))

    def _toggle_sidebar(self):
        if self.sidebar_expanded:
            self.sidebar_frame.configure(width=Spacing.SIDEBAR_COLLAPSED_WIDTH)
            self.sidebar_expanded = False
        else:
            self.sidebar_frame.configure(width=Spacing.SIDEBAR_WIDTH)
            self.sidebar_expanded = True

    def show_toolkit_tab(self, tab_index: int = 0):
        self.show_page("teacher_toolkit")
        tk_page = self.pages.get("teacher_toolkit")
        if tk_page and hasattr(tk_page, "select_tab"):
            self.after(50, lambda: tk_page.select_tab(tab_index))

    def _get_or_create_page(self, page_id: str):
        """요청된 페이지만 필요할 때 생성하는 초경량 지연 로딩(Lazy Loading)"""
        if page_id in self.pages:
            return self.pages[page_id]

        builder = getattr(self, "_page_builders", {}).get(page_id)
        if not builder:
            return None

        # 거대 서브페이지 (PageHakffice, PageHwpAutomation 등)
        if page_id in ("hakffice", "hwp_automation", "pdf_toolkit", "teacher_toolkit"):
            page_frame = builder(self.content_area)
            self.pages[page_id] = page_frame
        else:
            page_frame = tk.Frame(self.content_area, bg=Colors.BG)
            builder(page_frame)
            self.pages[page_id] = page_frame

        # 첫 로드 시 해당 페이지에 필요한 데이터 연동
        self._post_init_page(page_id)
        return page_frame

    def _post_init_page(self, page_id: str):
        try:
            if page_id == "approval":
                self._refresh_approval_lines()
            elif page_id == "student_ai":
                self._refresh_students_tree()
            elif page_id == "memo_mail":
                self._refresh_memo_list()
                self._refresh_todo_tree()
            elif page_id == "calendar":
                self._refresh_combined_calendar()
            elif page_id == "punui_budget":
                self._refresh_budget_ui()
        except Exception:
            pass

    def show_page(self, page_id: str):
        self.current_page_id = page_id

        # 지연 로딩: 미생성된 페이지는 클릭 시점에 0.05초 만에 생성
        if page_id not in self.pages:
            self._get_or_create_page(page_id)

        for pid, p in self.pages.items():
            if pid != page_id:
                if hasattr(p, "on_hide"):
                    try:
                        p.on_hide()
                    except Exception:
                        pass
                p.pack_forget()

        if page_id in self.pages:
            new_p = self.pages[page_id]
            if hasattr(new_p, "on_show"):
                try:
                    new_p.on_show()
                except Exception:
                    pass
            new_p.pack(fill="both", expand=True)

        for pid, btn in self.nav_buttons.items():
            if pid == page_id:
                btn.configure(bg="#0C2340", fg=Colors.PRIMARY)
            else:
                btn.configure(bg=Colors.NAVY, fg="#94A3B8")

        meta_map = {
            "briefing": ("🏠 홈 대시보드 · AI 업무 브리핑", "대시보드 > 홈"),
            "approval": ("📥 결재 · 문서함 (전자결재 & 공람)", "K-에듀파인 > 문서함"),
            "bokmu_chulgyeol": ("🏫 복무 · 출결 관리 (나이스 연동)", "나이스 > 복무 · 출결"),
            "punui_budget": ("💰 품의 · 예산 모니터링", "K-에듀파인 > 품의 · 예산"),
            "document_ai": ("📄 기안문 작성 AI 비서", "K-에듀파인 > 기안문 작성"),
            "doc_summary": ("📑 수신공문 요약 & 일정 알림", "K-에듀파인 > 공문 요약"),
            "student_ai": ("📝 학생 명렬 · 생기부 · 상담 케어", "나이스 > 학생 · 생기부"),
            "bokbut": ("⚡ 모두의 복붙 (생기부 자동화)", "교직 도구 > 모두의 복붙"),
            "memo_mail": ("📝 스마트 메모 & 메일", "교직 도구 > 스마트 메모"),
            "calendar": ("📅 학사 캘린더", "교직 도구 > 학사 캘린더"),
            "timetable_system": ("🕒 시간표 종합 관리 (교체·공강)", "교직 도구 > 시간표 관리"),
            "hakffice": ("📑 모두의 학피스 (공문서·시험지·서식 자동화)", "문서 · 툴킷 > 모두의 학피스"),
            "hwp_automation": ("🖋️ 한글 서식 자동화 (메일머지·일괄생성)", "문서 · 툴킷 > 한글 서식"),
            "pdf_toolkit": ("📑 PDF 종합 툴킷 (병합·분할·변환·보안)", "문서 · 툴킷 > PDF 툴킷"),
            "teacher_toolkit": ("🪑 교사용 툴킷 (자리배치·타이머·추첨)", "문서 · 툴킷 > 교사용 툴킷"),
            "evpn_tool": ("🌐 원격 EVPN 접속기", "설정 > 원격 EVPN"),
            "settings": ("⚙️ 환경설정 & API 연동", "설정 > 환경설정"),
        }
        title, breadcrumb = meta_map.get(page_id, ("대시보드", "홈"))
        self.lbl_page_title.configure(text=title)
        self.lbl_page_breadcrumb.configure(text=breadcrumb)

    # ==========================================
    # 전체 페이지 빌드 (초경량 즉시 기동 최적화)
    # ==========================================
    def _build_all_pages(self):
        """초기 기동 시 최초 홈 페이지만 0.1초 만에 빌드하고, 나머지는 클릭 시 지연 로드"""
        self._page_builders = {
            "briefing": self._build_page_briefing,
            "approval": self._build_page_approval,
            "bokmu_chulgyeol": self._build_page_bokmu_chulgyeol,
            "punui_budget": self._build_page_punui_budget,
            "document_ai": self._build_page_document_ai,
            "doc_summary": self._build_page_doc_summary,
            "student_ai": self._build_page_student_ai,
            "bokbut": self._build_page_bokbut,
            "memo_mail": self._build_page_memo_mail,
            "calendar": self._build_page_calendar,
            "timetable_system": self._build_page_timetable_system,
            "hakffice": lambda c: PageHakffice(c),
            "hwp_automation": lambda c: PageHwpAutomation(c),
            "pdf_toolkit": lambda c: PagePdfToolkit(c),
            "teacher_toolkit": lambda c: PageTeacherToolkit(c),
            "evpn_tool": self._build_page_evpn,
            "settings": self._build_page_settings,
        }
        # 최초 기본 페이지("briefing")만 신속 생성
        self._get_or_create_page("briefing")

    # =========================================================================
    # 페이지 1: 모두의 대시보드 - AI비서 홈 브리핑 (JARVIS HUD 3D)
    # =========================================================================
    def _build_page_briefing(self, parent: tk.Frame):
        # 자비스 AI비서 홈 브리핑 뷰 인스턴스화
        self.modu_briefing_view = ModuJarvisBriefingView(parent, on_navigate_page=self.show_page)
        self.modu_briefing_view.pack(fill="both", expand=True)
        self.ssampin_view = self.modu_briefing_view  # 하위 호환성 매핑

        # 기존 코드 호환성용 객체 매핑 (오류 방지)
        class _CompatKpiCard:
            def update_count(self, count):
                pass

        self.kpi_cards = {
            "approval": _CompatKpiCard(),
            "bulletin": _CompatKpiCard(),
            "bokmu": _CompatKpiCard(),
            "budget": _CompatKpiCard(),
            "dday": _CompatKpiCard(),
            "todos": _CompatKpiCard(),
        }
        self.txt_meal = tk.Text(parent)  # compat
        self.tree_timetable = ttk.Treeview(parent)  # compat
        self.txt_brief_memo = tk.Text(parent)  # compat

    # =========================================================================
    # 페이지 2: 나이스 복무 & 출결 관리 (연락처 필수 입력 & --force 완비)
    # =========================================================================
    def _build_page_bokmu_chulgyeol(self, parent: tk.Frame):
        panes = tk.PanedWindow(parent, orient="horizontal", bg=Colors.BG, sashrelief="flat", bd=0)
        panes.pack(fill="both", expand=True)

        # 좌측: 나이스 복무 자동 신청
        card_bokmu = CardFrame(panes, padx=16, pady=16)
        panes.add(card_bokmu, minsize=480)
        c_b = card_bokmu.get_container()

        tk.Label(c_b, text="나이스 복무(근무상황) 자동 신청", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_b, text="개인근무상황관리 화면에 자동 입력 및 승인요청(결재상신)을 수행합니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 8))

        tk.Label(c_b, text="근무상황 구분", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(2, 2))
        self.bokmu_chips = ChipGroup(
            c_b,
            options=["조퇴", "외출", "지각", "연가", "병조퇴", "병가", "41조연수"],
            initial_selection=0,
        )
        self.bokmu_chips.pack(fill="x", pady=(0, 6))

        row1 = tk.Frame(c_b, bg=Colors.CARD_BG)
        row1.pack(fill="x", pady=3)
        tk.Label(row1, text="신청 날짜:", font=Fonts.CAPTION_BOLD, bg=Colors.CARD_BG).pack(side="left")
        self.entry_bokmu_date = tk.Entry(row1, width=13, font=Fonts.CAPTION)
        self.entry_bokmu_date.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.entry_bokmu_date.pack(side="left", padx=(6, 12), ipady=3)

        tk.Label(row1, text="시간:", font=Fonts.CAPTION_BOLD, bg=Colors.CARD_BG).pack(side="left")
        self.entry_bokmu_start = tk.Entry(row1, width=7, font=Fonts.CAPTION)
        self.entry_bokmu_start.insert(0, "15:00")
        self.entry_bokmu_start.pack(side="left", padx=(4, 4), ipady=3)
        tk.Label(row1, text="~", bg=Colors.CARD_BG).pack(side="left")
        self.entry_bokmu_end = tk.Entry(row1, width=7, font=Fonts.CAPTION)
        self.entry_bokmu_end.insert(0, "16:20")
        self.entry_bokmu_end.pack(side="left", padx=(4, 0), ipady=3)

        row_c = tk.Frame(c_b, bg=Colors.CARD_BG)
        row_c.pack(fill="x", pady=3)
        tk.Label(row_c, text="비상 연락처 *:", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(side="left")
        self.entry_bokmu_contact = tk.Entry(row_c, width=18, font=Fonts.CAPTION)
        self.entry_bokmu_contact.insert(0, self.cfg.get("contact", "010-1234-5678"))
        self.entry_bokmu_contact.pack(side="left", padx=(6, 0), ipady=3)
        tk.Label(row_c, text="(나이스 복무 필수 항목)", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(side="left", padx=6)

        row_appr = tk.Frame(c_b, bg=Colors.CARD_BG)
        row_appr.pack(fill="x", pady=3)
        tk.Label(row_appr, text="결재선 프리셋 *:", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(side="left")
        self.entry_bokmu_apprline = tk.Entry(row_appr, width=18, font=Fonts.CAPTION)
        self.entry_bokmu_apprline.insert(0, self.cfg.get("approval_line", "기본결재선"))
        self.entry_bokmu_apprline.pack(side="left", padx=(6, 0), ipady=3)
        tk.Label(row_appr, text="(나이스에 등록된 결재선 이름, 예: 교감-교장)", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(side="left", padx=6)

        tk.Label(c_b, text="신청 사유", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(4, 2))
        self.entry_bokmu_reason = tk.Entry(c_b, font=Fonts.CAPTION, relief="solid", bd=1)
        self.entry_bokmu_reason.insert(0, "개인 사유")
        self.entry_bokmu_reason.pack(fill="x", pady=(0, 8), ipady=3)

        btn_box = tk.Frame(c_b, bg=Colors.CARD_BG)
        btn_box.pack(fill="x", pady=(2, 8))
        PrimaryButton(btn_box, text="복무 신청 및 상신 실행", command=lambda: self._execute_bokmu(dry_run=False)).pack(side="left", fill="x", expand=True, padx=(0, 4))
        SecondaryButton(btn_box, text="모의 점검 (Dry-run)", command=lambda: self._execute_bokmu(dry_run=True)).pack(side="right")

        tk.Label(c_b, text="복무 처리 로그", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(2, 2))
        self.txt_bokmu_log = tk.Text(c_b, height=8, font=Fonts.CODE, bg=Colors.NAVY, fg="#38bdf8", relief="flat", padx=10, pady=8, wrap="word")
        self.txt_bokmu_log.pack(fill="both", expand=True)
        self.txt_bokmu_log.insert("end", "[대기 중] 비상 연락처가 확인되었습니다. 복무 신청을 실행하세요.\n")

        # 우측: 나이스 학생 출결 일괄 자동 입력 & 월마감
        card_close = CardFrame(panes, padx=16, pady=16)
        panes.add(card_close, minsize=520)
        c_c = card_close.get_container()

        tk.Label(c_c, text="🏫 나이스 학생 출결 일괄 자동 입력 (학급담임)", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_c, text="번호 입력 시 마감 팝업(구분/종류/사유) 및 교시/종례 클릭 후 저장까지 100% 자동 입력합니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 6))

        # 1. 일자 선택 바
        date_row = tk.Frame(c_c, bg=Colors.CARD_BG)
        date_row.pack(fill="x", pady=(0, 6))
        tk.Label(date_row, text="출결 대상 일자:", font=Fonts.CAPTION_BOLD, bg=Colors.CARD_BG).pack(side="left")
        self.entry_cg_date = tk.Entry(date_row, width=13, font=Fonts.CAPTION)
        self.entry_cg_date.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.entry_cg_date.pack(side="left", padx=(6, 12), ipady=2)

        # 2. 학생 출결 빠른 추가 폼 (번호, 구분, 종류, 교시, 사유)
        add_box = tk.LabelFrame(c_c, text=" 빠른 학생 출결 등록 ", font=Fonts.TINY_BOLD, bg=Colors.CARD_BG, fg=Colors.PRIMARY, padx=8, pady=6)
        add_box.pack(fill="x", pady=(0, 6))

        # 첫째 줄: 번호 + 구분 + 종류
        f_row1 = tk.Frame(add_box, bg=Colors.CARD_BG)
        f_row1.pack(fill="x", pady=2)

        tk.Label(f_row1, text="학생 번호:", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(side="left")
        self.entry_cg_num = tk.Entry(f_row1, width=6, font=Fonts.CAPTION)
        self.entry_cg_num.pack(side="left", padx=(4, 12), ipady=2)

        tk.Label(f_row1, text="구분:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.combo_cg_gubun = ttk.Combobox(f_row1, values=["질병", "미인정", "기타", "출석인정"], state="readonly", width=8, font=Fonts.CAPTION)
        self.combo_cg_gubun.set("질병")
        self.combo_cg_gubun.pack(side="left", padx=(3, 10))

        tk.Label(f_row1, text="종류:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.combo_cg_jongryu = ttk.Combobox(f_row1, values=["결석", "지각", "조퇴", "결과"], state="readonly", width=6, font=Fonts.CAPTION)
        self.combo_cg_jongryu.set("결석")
        self.combo_cg_jongryu.pack(side="left", padx=(3, 4))
        self.combo_cg_jongryu.bind("<<ComboboxSelected>>", self._on_cg_jongryu_changed)

        # 둘째 줄: 교시/종례 + 사유 + 추가 버튼
        f_row2 = tk.Frame(add_box, bg=Colors.CARD_BG)
        f_row2.pack(fill="x", pady=2)

        tk.Label(f_row2, text="교시:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.combo_cg_gyosi = ttk.Combobox(f_row2, values=["종례 (결석)", "1교시", "2교시", "3교시", "4교시", "5교시", "6교시", "7교시"], state="readonly", width=10, font=Fonts.CAPTION)
        self.combo_cg_gyosi.set("종례 (결석)")
        self.combo_cg_gyosi.pack(side="left", padx=(3, 8))

        tk.Label(f_row2, text="사유:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.entry_cg_reason = tk.Entry(f_row2, font=Fonts.CAPTION)
        self.entry_cg_reason.insert(0, "감기")
        self.entry_cg_reason.pack(side="left", fill="x", expand=True, padx=(3, 6), ipady=2)
        self.entry_cg_reason.bind("<Return>", lambda e: self._add_chulgyeol_item())

        PrimaryButton(f_row2, text="➕ 목록 추가", command=self._add_chulgyeol_item).pack(side="right")

        # 3. 출결 일괄 입력 대상 목록 (Treeview: 번호 직접 입력, 이름 매칭 배제)
        tree_frame = tk.Frame(c_c, bg=Colors.CARD_BG)
        tree_frame.pack(fill="both", expand=True, pady=(0, 4))

        self.tree_chulgyeol = ttk.Treeview(
            tree_frame,
            columns=("num", "gubun", "jongryu", "period", "reason"),
            show="headings",
            height=5,
        )
        self.tree_chulgyeol.heading("num", text="학생 번호")
        self.tree_chulgyeol.heading("gubun", text="출결 구분")
        self.tree_chulgyeol.heading("jongryu", text="종류")
        self.tree_chulgyeol.heading("period", text="교시/종례")
        self.tree_chulgyeol.heading("reason", text="사유")

        self.tree_chulgyeol.column("num", width=65, anchor="center")
        self.tree_chulgyeol.column("gubun", width=75, anchor="center")
        self.tree_chulgyeol.column("jongryu", width=65, anchor="center")
        self.tree_chulgyeol.column("period", width=85, anchor="center")
        self.tree_chulgyeol.column("reason", width=160, anchor="w")

        cg_scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree_chulgyeol.yview)
        self.tree_chulgyeol.configure(yscrollcommand=cg_scroll.set)
        self.tree_chulgyeol.pack(side="left", fill="both", expand=True)
        cg_scroll.pack(side="right", fill="y")

        # 목록 버튼 바
        list_btn_bar = tk.Frame(c_c, bg=Colors.CARD_BG)
        list_btn_bar.pack(fill="x", pady=(2, 4))
        GhostButton(list_btn_bar, text="선택 삭제", command=self._delete_chulgyeol_item).pack(side="left", padx=(0, 4))
        GhostButton(list_btn_bar, text="목록 비우기", command=self._clear_chulgyeol_items).pack(side="left")

        # 실행 버튼 바
        action_row = tk.Frame(c_c, bg=Colors.CARD_BG)
        action_row.pack(fill="x", pady=(4, 6))
        PrimaryButton(action_row, text="🚀 나이스 출결 일괄 자동 입력 실행", command=lambda: self._execute_batch_chulgyeol(dry_run=False)).pack(side="left", fill="x", expand=True, padx=(0, 4))
        SecondaryButton(action_row, text="모의 점검 (Dry-run)", command=lambda: self._execute_batch_chulgyeol(dry_run=True)).pack(side="left", padx=(0, 4))

        # 하단 컴팩트 월마감 바 (원클릭 월마감 지원)
        close_bar = tk.Frame(c_c, bg="#0C203B", padx=8, pady=4)
        close_bar.pack(fill="x", pady=(2, 4))
        tk.Label(close_bar, text="마감년월:", font=Fonts.TINY_BOLD, fg=Colors.PRIMARY, bg="#0C203B").pack(side="left")
        self.entry_close_ym = tk.Entry(close_bar, width=8, font=Fonts.TINY)
        self.entry_close_ym.insert(0, datetime.now().strftime("%Y-%m"))
        self.entry_close_ym.pack(side="left", padx=(4, 6))

        self.var_close_force = tk.BooleanVar(value=False)
        tk.Checkbutton(close_bar, text="강제(--force)", variable=self.var_close_force, bg="#0C203B", fg="#94A3B8", font=Fonts.TINY).pack(side="left", padx=(0, 6))

        GhostButton(close_bar, text="일·월마감 실행", command=lambda: self._execute_month_close(do_close=True, do_download=False)).pack(side="right", padx=2)
        GhostButton(close_bar, text="출결현황 다운", command=lambda: self._execute_month_close(do_close=False, do_download=True)).pack(side="right", padx=2)

        # 실시간 진행 로그 뷰
        tk.Label(c_c, text="출결 처리 실시간 콘솔 로그", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(2, 2))
        self.txt_close_log = tk.Text(c_c, height=6, font=Fonts.CODE, bg=Colors.NAVY, fg="#4ade80", relief="flat", padx=10, pady=6, wrap="word")
        self.txt_close_log.pack(fill="both", expand=True)
        self.txt_close_log.insert("end", "[시스템 대기] 번호와 사유를 입력하여 목록에 추가한 뒤 [출결 일괄 자동 입력 실행]을 누르세요.\n")

    def _on_cg_jongryu_changed(self, event=None):
        jong = self.combo_cg_jongryu.get()
        if jong == "결석":
            self.combo_cg_gyosi.set("종례 (결석)")
        elif self.combo_cg_gyosi.get() == "종례 (결석)":
            self.combo_cg_gyosi.set("1교시" if jong == "지각" else "6교시")

    def _add_chulgyeol_item(self):
        num = self.entry_cg_num.get().strip()
        if not num:
            messagebox.showwarning("입력 안내", "학생 번호를 입력하세요.", parent=self)
            return

        gubun = self.combo_cg_gubun.get().strip()
        jongryu = self.combo_cg_jongryu.get().strip()
        period_str = self.combo_cg_gyosi.get().strip()
        reason = self.entry_cg_reason.get().strip() or "개인 사유"

        # Treeview에 추가 (학생 번호 및 사유만 명시, 이름 매칭 배제)
        unique_iid = f"cg_{num}_{jongryu}_{len(self.tree_chulgyeol.get_children())}"
        self.tree_chulgyeol.insert(
            "",
            "end",
            iid=unique_iid,
            values=(f"{num}번", gubun, jongryu, period_str, reason)
        )
        # 번호창 비우고 포커스
        self.entry_cg_num.delete(0, "end")
        self.entry_cg_num.focus_set()

    def _delete_chulgyeol_item(self):
        sel = self.tree_chulgyeol.selection()
        for item in sel:
            self.tree_chulgyeol.delete(item)

    def _clear_chulgyeol_items(self):
        for item in self.tree_chulgyeol.get_children():
            self.tree_chulgyeol.delete(item)

    def _execute_batch_chulgyeol(self, dry_run: bool = False):
        try:
            rows = self.tree_chulgyeol.get_children()
            if not rows:
                messagebox.showwarning("입력 필요", "출결을 입력할 학생을 최소 1명 이상 목록에 추가하세요.", parent=self)
                return

            target_date = self.entry_cg_date.get().strip()
            if not target_date:
                messagebox.showwarning("날짜 필요", "출결 대상 일자를 입력하세요.", parent=self)
                return

            items = []
            for r in rows:
                vals = self.tree_chulgyeol.item(r)["values"]
                raw_num, gubun, jongryu, p_str, reason = vals[0], vals[1], vals[2], vals[3], vals[4]
                
                # 번호 숫자 추출
                m_num = re.search(r"(\d+)", str(raw_num))
                num_clean = m_num.group(1) if m_num else str(raw_num).strip()

                # 교시 추출
                p_nums = []
                m_p = re.search(r"(\d+)", str(p_str))
                if m_p:
                    p_nums.append(int(m_p.group(1)))

                items.append({
                    "number": num_clean,
                    "gubun": str(gubun),
                    "jongryu": str(jongryu),
                    "reason": str(reason),
                    "periods": p_nums,
                })

            self.txt_close_log.delete("1.0", "end")
            self.txt_close_log.insert("end", f"[{target_date}] 학생 출결 일괄 자동 입력 시작 (총 {len(items)}명, 모의실행={dry_run})\n")

            def _on_status(msg):
                def _u():
                    self.txt_close_log.insert("end", f"  {msg}\n")
                    self.txt_close_log.see("end")
                self.after(0, _u)

            def _on_finish(ok, msg):
                def _d():
                    if ok:
                        ToastNotification.show(self, f"학생 출결 일괄 입력이 성공적으로 완료되었습니다: {msg}")
                    else:
                        messagebox.showerror("출결 입력 오류", f"{msg}\n\n💡 조치방법: 나이스 로그인 세션 및 크롬 브라우저를 확인하세요.")
                self.after(0, _d)

            automation_launcher.launch_chulgyeol(
                target_date,
                items,
                dry_run=dry_run,
                on_status=_on_status,
                on_finish=_on_finish
            )
        except Exception as ex:
            import traceback
            tb = traceback.format_exc()
            self.txt_close_log.insert("end", f"❌ 실행 오류 발생: {ex}\n{tb}\n")
            messagebox.showerror("출결 자동 입력 오류", f"실행 중 예외가 발생했습니다:\n{ex}")

    def _execute_bokmu(self, dry_run: bool = False):
        b_type = self.bokmu_chips.get_selected()
        t_date = self.entry_bokmu_date.get().strip()
        s_time = self.entry_bokmu_start.get().strip()
        e_time = self.entry_bokmu_end.get().strip()
        reason = self.entry_bokmu_reason.get().strip()
        contact = self.entry_bokmu_contact.get().strip()
        appr_line = self.entry_bokmu_apprline.get().strip()

        if not contact:
            contact = "010-1234-5678"
            self.entry_bokmu_contact.insert(0, contact)

        if not appr_line:
            appr_line = "기본결재선"
            self.entry_bokmu_apprline.insert(0, appr_line)

        self.cfg["contact"] = contact
        self.cfg["approval_line"] = appr_line
        config_manager.save_config({"contact": contact, "approval_line": appr_line})

        self.txt_bokmu_log.delete("1.0", "end")
        self.txt_bokmu_log.insert("end", f"[{'모의실행' if dry_run else '실행'}] {t_date} {b_type} ({s_time}~{e_time}) 연락처: {contact} 결재선: {appr_line} 사유: {reason}\n")

        def _on_status(msg):
            def _u():
                self.txt_bokmu_log.insert("end", f"  {msg}\n")
                self.txt_bokmu_log.see("end")
            self.after(0, _u)

        def _on_finish(ok, msg):
            def _d():
                if ok:
                    ToastNotification.show(self, f"복무 신청이 성공적으로 완료되었습니다: {msg}")
                else:
                    messagebox.showerror("복무 신청 오류", f"{msg}\n(연락처 및 결재선 프리셋 이름을 확인하세요)")
            self.after(0, _d)

        automation_launcher.launch_bokmu(b_type, t_date, s_time, e_time, reason, contact=contact, approval_line=appr_line, dry_run=dry_run, on_status=_on_status, on_finish=_on_finish)

    def _execute_month_close(self, do_close: bool, do_download: bool):
        ym = self.entry_close_ym.get().strip()
        force = self.var_close_force.get()
        if not ym:
            messagebox.showwarning("입력 필요", "마감 대상 년월(YYYY-MM)을 입력하세요.")
            return

        self.txt_close_log.delete("1.0", "end")
        self.txt_close_log.insert("end", f"[{ym}] 월마감 작업 시작 (마감={do_close}, 다운로드={do_download}, 강제마감={force})\n")

        def _on_status(msg):
            def _u():
                self.txt_close_log.insert("end", f"  {msg}\n")
                self.txt_close_log.see("end")
            self.after(0, _u)

        def _on_finish(ok, msg):
            def _d():
                if ok:
                    ToastNotification.show(self, f"월마감 작업이 완료되었습니다: {msg}")
                else:
                    hint = "다른 크롬 브라우저 창을 모두 닫고 다시 실행해 보세요." if "TargetClosed" in msg else "월말 전 마감 시 '--force' 체크 후 실행하세요."
                    messagebox.showerror("월마감 안내", f"{msg}\n\n💡 조치방법: {hint}")
            self.after(0, _d)

        automation_launcher.launch_month_close(ym, do_close=do_close, do_download=do_download, force=force, on_status=_on_status, on_finish=_on_finish)

    # =========================================================================
    # 페이지 3: 에듀파인 품의 & 학급 예산 실시간 모니터링 (신규 기능 2)
    # =========================================================================
    def _build_page_punui_budget(self, parent: tk.Frame):
        panes = tk.PanedWindow(parent, orient="horizontal", bg=Colors.BG, sashrelief="flat", bd=0)
        panes.pack(fill="both", expand=True)

        # 좌측 50%: 학급/학년 배정 예산 실시간 잔액 모니터링 (신규 기능 2)
        card_bgt = CardFrame(panes, padx=16, pady=16)
        panes.add(card_bgt, minsize=480)
        c_bg = card_bgt.get_container()

        tk.Label(c_bg, text="📊 학급 · 학년 배정 예산 실시간 모니터링", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_bg, text="과목별 배정액, 누적 지출액, 잔액 및 실시간 집행률(%)을 한눈에 관리합니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 8))

        # 총괄 KPI 바
        self.kpi_budget_frame = tk.Frame(c_bg, bg=Colors.PRIMARY_LIGHT, padx=12, pady=10)
        self.kpi_budget_frame.pack(fill="x", pady=(0, 10))

        self.lbl_budget_total = tk.Label(self.kpi_budget_frame, text="총 배정액: 0원 | 잔액: 0원 (집행률 0.0%)", font=Fonts.SUBTITLE, fg=Colors.PRIMARY, bg=Colors.PRIMARY_LIGHT)
        self.lbl_budget_total.pack(anchor="w")

        # 예산 과목 리스트 트리뷰
        tk.Label(c_bg, text="예산 과목별 집행 현황", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(2, 2))
        self.tree_budget = ttk.Treeview(c_bg, columns=("cat", "alloc", "spent", "bal", "rate"), show="headings", height=6)
        self.tree_budget.heading("cat", text="예산 과목")
        self.tree_budget.heading("alloc", text="배정액")
        self.tree_budget.heading("spent", text="지출액")
        self.tree_budget.heading("bal", text="현재 잔액")
        self.tree_budget.heading("rate", text="집행률")
        self.tree_budget.column("cat", width=150, anchor="w")
        self.tree_budget.column("alloc", width=80, anchor="e")
        self.tree_budget.column("spent", width=80, anchor="e")
        self.tree_budget.column("bal", width=80, anchor="e")
        self.tree_budget.column("rate", width=60, anchor="center")
        self.tree_budget.pack(fill="both", expand=True, pady=4)
        self.tree_budget.bind("<<TreeviewSelect>>", self._on_select_budget)

        # 지출 내역 추가 바
        exp_add_frame = tk.Frame(c_bg, bg=Colors.CARD_BG)
        exp_add_frame.pack(fill="x", pady=(6, 4))
        tk.Label(exp_add_frame, text="지출항목:", font=Fonts.TINY, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.entry_exp_title = tk.Entry(exp_add_frame, width=14, font=Fonts.CAPTION, bg="#08101E", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        self.entry_exp_title.insert(0, "학급 물품 구입")
        self.entry_exp_title.pack(side="left", padx=4, ipady=2)

        tk.Label(exp_add_frame, text="금액(원):", font=Fonts.TINY, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.entry_exp_amount = tk.Entry(exp_add_frame, width=10, font=Fonts.CAPTION, bg="#08101E", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        self.entry_exp_amount.insert(0, "25000")
        self.entry_exp_amount.pack(side="left", padx=4, ipady=2)

        SecondaryButton(exp_add_frame, text="지출 기록 차감", command=self._add_expense).pack(side="right")

        # 우측 50%: K-에듀파인 지출품의 & 검수
        card_punui = CardFrame(panes, padx=16, pady=16)
        panes.add(card_punui, minsize=480)
        c_p = card_punui.get_container()

        tk.Label(c_p, text="K-에듀파인 지출품의 & 검수", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_p, text="지출 품의서를 작성하여 에듀파인에 자동 채우기 및 결재 상신을 진행합니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 8))

        tk.Label(c_p, text="품의 제목 *", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(2, 2))
        self.entry_punui_title = tk.Entry(c_p, font=Fonts.CAPTION, bg="#08101E", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        self.entry_punui_title.insert(0, "2026학년도 1학기 학습 활동 물품 구입")
        self.entry_punui_title.pack(fill="x", pady=(0, 6), ipady=3)

        row_p1 = tk.Frame(c_p, bg=Colors.CARD_BG)
        row_p1.pack(fill="x", pady=2)
        tk.Label(row_p1, text="예산 과목:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.entry_punui_budget = tk.Entry(row_p1, width=16, font=Fonts.CAPTION, bg="#08101E", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        self.entry_punui_budget.insert(0, "실험실습재료비")
        self.entry_punui_budget.pack(side="left", padx=(6, 12), ipady=3)

        tk.Label(row_p1, text="과제카드:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.entry_punui_card = tk.Entry(row_p1, width=16, font=Fonts.CAPTION, bg="#08101E", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        self.entry_punui_card.insert(0, "교과교육활동")
        self.entry_punui_card.pack(side="left", padx=(6, 0), ipady=3)

        tk.Label(c_p, text="품목 내역 (품명 | 규격 | 수량 | 단가)", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(4, 2))
        self.txt_punui_items = tk.Text(c_p, height=4, font=Fonts.CAPTION, bg="#08101E", fg="#00F0FF", insertbackground="#00F0FF", relief="solid", bd=1, padx=10, pady=6, wrap="word")
        default_items = "우드락 5T | 610x910 | 10개 | 3050원\n배송비 | 1회 | 1개 | 3000원"
        self.txt_punui_items.insert("1.0", default_items)
        self.txt_punui_items.pack(fill="x", pady=(0, 6))

        btn_p_box = tk.Frame(c_p, bg=Colors.CARD_BG)
        btn_p_box.pack(fill="x", pady=(2, 6))
        SecondaryButton(btn_p_box, text="품의 목록 열기", command=lambda: automation_launcher.launch_punui("열기")).pack(side="left", padx=2)
        SecondaryButton(btn_p_box, text="미처리 검수 조회", command=lambda: self._execute_inspect(do_reg=False)).pack(side="left", padx=2)
        PrimaryButton(btn_p_box, text="화면 채우기 + 결재올림", command=self._execute_punui_submit).pack(side="right", padx=2)

        tk.Label(c_p, text="품의 & 검수 처리 콘솔", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(4, 2))
        self.txt_punui_log = tk.Text(c_p, height=6, font=Fonts.CODE, bg="#050811", fg="#00F0FF", insertbackground="#00F0FF", relief="flat", padx=10, pady=6, wrap="word")
        self.txt_punui_log.pack(fill="both", expand=True)
        self.txt_punui_log.insert("end", "[시스템 준비] 예산 모니터링 및 품의 자동화 엔진이 연결되었습니다.\n")

    def _refresh_budget_ui(self):
        if not hasattr(self, "tree_budget") or not self.tree_budget.winfo_exists():
            return
        for item in self.tree_budget.get_children():
            self.tree_budget.delete(item)
        summary = budget_manager.get_budget_summary()
        if hasattr(self, "lbl_budget_total") and self.lbl_budget_total.winfo_exists():
            self.lbl_budget_total.configure(
                text=f"총 배정액: {summary['total_allocated']:,}원 | 잔액: {summary['total_balance']:,}원 (집행률 {summary['overall_rate']}%)"
            )
        if "budget" in getattr(self, "kpi_cards", {}):
            try:
                self.kpi_cards["budget"].update_count(summary["total_balance"])
            except Exception:
                pass

        for b in summary.get("items", []):
            try:
                self.tree_budget.insert(
                    "", "end", iid=b["id"],
                    values=(b["category"], f"{b['allocated']:,}원", f"{b['spent']:,}원", f"{b['balance']:,}원", f"{b['rate']}%")
                )
            except Exception:
                pass

    def _on_select_budget(self, event):
        sel = self.tree_budget.selection()
        if sel:
            bid = sel[0]
            summary = budget_manager.get_budget_summary()
            target = next((b for b in summary["items"] if b["id"] == bid), None)
            if target:
                self.entry_punui_budget.delete(0, "end")
                clean_name = target["category"].split("(")[0].strip()
                self.entry_punui_budget.insert(0, clean_name)

    def _add_expense(self):
        sel = self.tree_budget.selection()
        if not sel:
            messagebox.showinfo("안내", "지출을 차감할 예산 과목을 위 목록에서 선택하세요.")
            return
        bid = sel[0]
        title = self.entry_exp_title.get().strip()
        amt_str = self.entry_exp_amount.get().strip()
        try:
            amt = int(''.join(filter(str.isdigit, amt_str)))
        except Exception:
            messagebox.showwarning("입력 오류", "지출 금액을 숫자로 입력하세요.")
            return

        summary = budget_manager.get_budget_summary()
        target = next((b for b in summary["items"] if b["id"] == bid), None)
        if target and amt > target["balance"]:
            if not messagebox.askyesno("예산 초과 경고", f"현재 잔액({target['balance']:,}원)보다 지출액({amt:,}원)이 큽니다. 그래도 기록하시겠습니까?"):
                return

        budget_manager.add_expense_record(bid, title, amt)
        self._refresh_budget_ui()
        ToastNotification.show(self, f"'{title}' 지출({amt:,}원)이 정상 기록되었습니다.")

    def _execute_punui_submit(self):
        title = self.entry_punui_title.get().strip()
        budget = self.entry_punui_budget.get().strip()
        card = self.entry_punui_card.get().strip()
        items_raw = self.txt_punui_items.get("1.0", "end-1c").strip().splitlines()

        parsed_items = []
        for line in items_raw:
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 4:
                try:
                    qty = int(''.join(filter(str.isdigit, parts[2])))
                    price = int(''.join(filter(str.isdigit, parts[3])))
                    parsed_items.append({"내용": parts[0], "규격": parts[1], "수량": qty, "단가": price})
                except Exception:
                    pass
            elif len(parts) >= 1 and parts[0]:
                parsed_items.append({"내용": parts[0], "수량": 1, "단가": 10000})

        punui_data = {
            "제목": title,
            "개요": f"{title}을 다음과 같이 추진하고자 합니다.\n1. 품목: 세부 내역 참조\n2. 예산: {budget}\n끝.",
            "예산": budget,
            "품목": parsed_items if parsed_items else [{"내용": "수업 활동 물품", "수량": 1, "단가": 10000}],
            "과제카드": card,
            "공개여부": "공개",
            "결재선": "나의결재선",
        }

        self.txt_punui_log.delete("1.0", "end")
        self.txt_punui_log.insert("end", f"[품의 상신 시작] {title} ({budget})\n")

        def _on_status(msg):
            def _u():
                self.txt_punui_log.insert("end", f"  {msg}\n")
                self.txt_punui_log.see("end")
            self.after(0, _u)

        def _on_finish(ok, msg):
            def _d():
                if ok:
                    ToastNotification.show(self, "품의가 에듀파인에 성공적으로 입력되었습니다.")
                else:
                    messagebox.showerror("품의 오류", msg)
            self.after(0, _d)

        automation_launcher.launch_punui("채우기", punui_data, do_save=True, do_submit=True, on_status=_on_status, on_finish=_on_finish)

    def _execute_inspect(self, do_reg: bool):
        self.txt_punui_log.delete("1.0", "end")
        self.txt_punui_log.insert("end", f"[검수 작업] {'일괄 등록' if do_reg else '목록 조회'}\n")

        def _on_status(msg):
            def _u():
                self.txt_punui_log.insert("end", f"  {msg}\n")
                self.txt_punui_log.see("end")
            self.after(0, _u)

        def _on_finish(ok, msg):
            def _d():
                if ok:
                    ToastNotification.show(self, "물품 검수 조회가 완료되었습니다.")
                else:
                    messagebox.showerror("검수 오류", msg)
            self.after(0, _d)

        automation_launcher.launch_inspect(do_register=do_reg, on_status=_on_status, on_finish=_on_finish)

    # =========================================================================
    # 페이지 4: 수신공문 AI 3줄 요약 & 마감기한 D-day 봇 (신규 기능 1)
    # =========================================================================
    def _build_page_doc_summary(self, parent: tk.Frame):
        panes = tk.PanedWindow(parent, orient="horizontal", bg=Colors.BG, sashrelief="flat", bd=0)
        panes.pack(fill="both", expand=True)

        card_in = CardFrame(panes, padx=16, pady=16)
        panes.add(card_in, minsize=460)
        c_i = card_in.get_container()

        tk.Label(c_i, text="📑 에듀파인 수신공문 텍스트 입력", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_i, text="공문 본문이나 기안문을 붙여넣으면 Gemini AI가 3줄 요약과 D-day를 자동 추출합니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 8))

        preset_row = tk.Frame(c_i, bg=Colors.CARD_BG)
        preset_row.pack(fill="x", pady=(0, 8))
        GhostButton(preset_row, text="📄 방과후 결과보고 공문", command=lambda: self._load_doc_summary_sample("방과후")).pack(side="left", padx=2)
        GhostButton(preset_row, text="📄 안전점검 계획 공문", command=lambda: self._load_doc_summary_sample("안전점검")).pack(side="left", padx=2)
        GhostButton(preset_row, text="📄 교육과정 편제 공문", command=lambda: self._load_doc_summary_sample("교육과정")).pack(side="left", padx=2)

        self.txt_summary_input = tk.Text(c_i, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, selectbackground=Colors.PRIMARY, selectforeground="#050811", relief="solid", bd=1, padx=10, pady=8, wrap="word", height=14)
        self.txt_summary_input.pack(fill="both", expand=True, pady=(0, 8))
        self._load_doc_summary_sample("방과후")

        self.btn_run_summary = PrimaryButton(c_i, text="✨ AI 3줄 요약 & 마감기한 D-day 분석 실행", command=self._run_doc_summary)
        self.btn_run_summary.pack(fill="x")

        # 우측: 요약 결과 및 D-day 카드
        card_out = CardFrame(panes, padx=16, pady=16)
        panes.add(card_out, minsize=500)
        c_o = card_out.get_container()

        head_row = tk.Frame(c_o, bg=Colors.CARD_BG)
        head_row.pack(fill="x", pady=(0, 8))
        tk.Label(head_row, text="🎯 AI 분석 결과 및 D-day 알림", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(side="left")

        self.lbl_dday_badge = tk.Label(head_row, text="D-day 대기 중", font=Fonts.SUBTITLE, fg=Colors.PRIMARY, bg=Colors.PRIMARY_LIGHT, padx=10, pady=4)
        self.lbl_dday_badge.pack(side="right")

        self.lbl_summary_title = tk.Label(c_o, text="공문을 분석하면 핵심 요약이 표시됩니다.", font=Fonts.SUBTITLE, fg=Colors.TEXT, bg=Colors.CARD_BG, wraplength=480, justify="left")
        self.lbl_summary_title.pack(anchor="w", pady=(4, 8))

        # 3줄 요약 카드
        card_3lines = tk.Frame(c_o, bg=Colors.CHIP_BG, padx=14, pady=12)
        card_3lines.pack(fill="x", pady=(0, 10))

        tk.Label(card_3lines, text="📌 핵심 3줄 브리핑", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CHIP_BG).pack(anchor="w", pady=(0, 4))
        self.lbl_line1 = tk.Label(card_3lines, text="• 1. 추진 목적 및 배경 요약", font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CHIP_BG, wraplength=450, justify="left")
        self.lbl_line1.pack(anchor="w", pady=2)
        self.lbl_line2 = tk.Label(card_3lines, text="• 2. 주요 세부 운영 및 대상", font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CHIP_BG, wraplength=450, justify="left")
        self.lbl_line2.pack(anchor="w", pady=2)
        self.lbl_line3 = tk.Label(card_3lines, text="• 3. 행정 협조 및 제출 서식", font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CHIP_BG, wraplength=450, justify="left")
        self.lbl_line3.pack(anchor="w", pady=2)

        # 제출 마감일 및 행정사항
        meta_box = tk.Frame(c_o, bg=Colors.CARD_BG)
        meta_box.pack(fill="x", pady=(0, 10))
        self.lbl_due_date = tk.Label(meta_box, text="📅 제출 마감일: 미정", font=Fonts.CAPTION_BOLD, fg=Colors.DANGER, bg=Colors.CARD_BG)
        self.lbl_due_date.pack(anchor="w", pady=2)
        self.lbl_action_items = tk.Label(meta_box, text="📋 행정 조치: 공문 내용 분석 대기 중", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG, wraplength=480, justify="left")
        self.lbl_action_items.pack(anchor="w", pady=2)

        # 캘린더 자동 등록 버튼
        self.btn_add_to_cal = SecondaryButton(c_o, text="📅 이 마감일을 캘린더에 자동 등록", command=self._add_due_to_calendar)
        self.btn_add_to_cal.pack(fill="x", pady=(10, 0))

    def _load_doc_summary_sample(self, key: str):
        sample = doc_summarizer.SAMPLE_DOCUMENTS.get(key, {})
        if sample:
            self.txt_summary_input.delete("1.0", "end")
            self.txt_summary_input.insert("1.0", sample.get("content", ""))

    def _run_doc_summary(self):
        api_key = self.cfg.get("gemini_api_key", "").strip()
        if not api_key:
            messagebox.showwarning("API Key 필요", "[환경설정] 탭에서 Gemini API Key를 먼저 입력해 주세요.")
            self.show_page("settings")
            return

        text = self.txt_summary_input.get("1.0", "end-1c").strip()
        if not text:
            messagebox.showwarning("내용 없음", "분석할 공문 내용을 입력하세요.")
            return

        self.btn_run_summary.configure(state="disabled", text="AI 공문 분석 중...")
        self.lbl_summary_title.configure(text="Gemini AI가 수신 공문을 분석하고 있습니다...")

        def _worker():
            ok, result, msg = doc_summarizer.summarize_official_document(api_key, text, self.cfg.get("gemini_model", "gemini-2.5-flash-lite"))

            def _done():
                self.btn_run_summary.configure(state="normal", text="✨ AI 3줄 요약 & 마감기한 D-day 분석 실행")
                if ok:
                    self.last_summarized_doc = result
                    self.lbl_summary_title.configure(text=f"제목: {result.get('title', '공문 요약')}")
                    lines = result.get("summary_3lines", [])
                    if len(lines) >= 1:
                        self.lbl_line1.configure(text=lines[0])
                    if len(lines) >= 2:
                        self.lbl_line2.configure(text=lines[1])
                    if len(lines) >= 3:
                        self.lbl_line3.configure(text=lines[2])

                    dday = result.get("d_day", 0)
                    due_date = result.get("due_date", "")
                    due_time = result.get("due_time", "17:00")
                    d_badge_txt = f"🚨 D-Day 당일!" if dday == 0 else (f"⚠️ D-{dday}일 남음" if dday > 0 else f"마감 경과 ({abs(dday)}일 전)")
                    badge_color = Colors.DANGER if dday <= 3 else Colors.PRIMARY
                    self.lbl_dday_badge.configure(text=d_badge_txt, fg=badge_color)
                    self.lbl_due_date.configure(text=f"📅 제출 마감일시: {due_date} {due_time}까지")
                    self.lbl_action_items.configure(text=f"📋 행정 조치: {', '.join(result.get('action_items', []))}")
                    ToastNotification.show(self, "공문 3줄 요약 및 마감기한이 추출되었습니다.")
                    if "dday" in self.kpi_cards:
                        self.kpi_cards["dday"].update_count(max(0, dday))
                else:
                    messagebox.showerror("분석 오류", msg)

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def _add_due_to_calendar(self):
        if not self.last_summarized_doc:
            messagebox.showinfo("안내", "먼저 공문을 분석해 주세요.")
            return
        ok, msg = doc_summarizer.register_due_to_calendar(self.last_summarized_doc)
        if ok:
            ToastNotification.show(self, msg)
            self._refresh_combined_calendar()
            if hasattr(self, "ssampin_view"):
                self.ssampin_view.refresh_all()
        else:
            messagebox.showerror("오류", msg)

    # =========================================================================
    # 페이지 5: 공문 기안문 작성 AI 비서
    # =========================================================================
    def _build_page_document_ai(self, parent: tk.Frame):
        panes = tk.PanedWindow(parent, orient="horizontal", bg=Colors.BG, sashrelief="flat", bd=0)
        panes.pack(fill="both", expand=True)

        card_input = CardFrame(panes, padx=16, pady=16)
        panes.add(card_input, minsize=420)
        c_in = card_input.get_container()

        tk.Label(c_in, text="공문서 기안 정보 입력", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_in, text="핵심 요점만 적으면 교육부·행안부 공문 규격 기안문으로 완성합니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 10))

        tk.Label(c_in, text="공문 유형 선택", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(4, 4))
        self.doc_type_chips = ChipGroup(
            c_in,
            options=["내부결재 (운영 계획)", "시행문 (가정통신)", "품의 연계 (지출)", "출장·연수 계획"],
            initial_selection=0,
        )
        self.doc_type_chips.pack(fill="x", pady=(0, 10))

        title_head = tk.Frame(c_in, bg=Colors.CARD_BG)
        title_head.pack(fill="x", pady=(2, 2))
        tk.Label(title_head, text="공문 제목 *", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.lbl_title_count = tk.Label(title_head, text="0자", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG)
        self.lbl_title_count.pack(side="right")

        self.entry_doc_title = tk.Entry(c_in, font=Fonts.CAPTION, relief="solid", bd=1, highlightthickness=0)
        self.entry_doc_title.insert(0, "2026학년도 1학기 방과후학교 프로그램 운영 계획")
        self.entry_doc_title.pack(fill="x", pady=(0, 8), ipady=4)
        self.entry_doc_title.bind("<KeyRelease>", lambda e: self.lbl_title_count.configure(text=f"{len(self.entry_doc_title.get())}자"))

        tk.Label(c_in, text="관련 근거 (선택)", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(2, 2))
        self.entry_doc_basis = tk.Entry(c_in, font=Fonts.CAPTION, relief="solid", bd=1, highlightthickness=0)
        self.entry_doc_basis.insert(0, "2026학년도 본교 교육과정 운영 계획 및 방과후학교 운영 지침")
        self.entry_doc_basis.pack(fill="x", pady=(0, 8), ipady=4)

        content_head = tk.Frame(c_in, bg=Colors.CARD_BG)
        content_head.pack(fill="x", pady=(2, 2))
        tk.Label(content_head, text="핵심 내용 및 세부 일정 (자유 기술) *", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.lbl_content_count = tk.Label(content_head, text="0자", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG)
        self.lbl_content_count.pack(side="right")

        self.txt_doc_points = tk.Text(c_in, height=6, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, selectbackground=Colors.PRIMARY, selectforeground="#050811", relief="solid", bd=1, padx=10, pady=8, wrap="word")
        default_pts = "• 운영기간: 2026. 03. 15. ~ 2026. 07. 10. (주 2회, 회당 90분)\n• 대상: 1~3학년 희망 학생\n• 개설 강좌: 국어, 영어, 수학 등 총 6개 강좌\n• 강사비 및 수강료: 교육청 지원금 및 수익자 부담 활용\n• 행정사항: 수강 신청 접수 및 강사 계약 체결 추진"
        self.txt_doc_points.insert("1.0", default_pts)
        self.txt_doc_points.pack(fill="both", expand=True, pady=(0, 6))
        self.txt_doc_points.bind("<KeyRelease>", self._update_doc_point_count)

        preset_bar = tk.Frame(c_in, bg=Colors.CARD_BG)
        preset_bar.pack(fill="x", pady=(0, 8))
        GhostButton(preset_bar, text="📋 방과후 템플릿", command=lambda: self._load_doc_sample("방과후")).pack(side="left", padx=2)
        GhostButton(preset_bar, text="🚌 체험학습 템플릿", command=lambda: self._load_doc_sample("체험학습")).pack(side="left", padx=2)
        GhostButton(preset_bar, text="👨‍👩‍👧 상담주간 템플릿", command=lambda: self._load_doc_sample("상담주간")).pack(side="left", padx=2)

        self.lbl_doc_inline_err = tk.Label(c_in, text="", font=Fonts.TINY, fg=Colors.DANGER, bg=Colors.CARD_BG)
        self.lbl_doc_inline_err.pack(anchor="w", pady=(0, 4))

        self.btn_gen_doc = PrimaryButton(c_in, text="기안문 생성 (Ctrl+Enter)", command=self._generate_official_document)
        self.btn_gen_doc.pack(fill="x")

        card_preview = CardFrame(panes, padx=16, pady=16)
        panes.add(card_preview, minsize=520)
        c_pre = card_preview.get_container()

        pre_head = tk.Frame(c_pre, bg=Colors.CARD_BG)
        pre_head.pack(fill="x", pady=(0, 8))

        tk.Label(pre_head, text="A4 기안문 규격 미리보기", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")

        self.lbl_standards_badge = tk.Label(
            pre_head,
            text="✓ 교육부 공문서 규격 통과",
            font=Fonts.TINY,
            fg=Colors.SUCCESS,
            bg=Colors.SUCCESS_LIGHT,
            padx=8,
            pady=2,
        )
        self.lbl_standards_badge.pack(side="left", padx=10)

        self.btn_copy_doc = SecondaryButton(pre_head, text="전체 복사 (Ctrl+Shift+C)", command=self._copy_document_to_clipboard)
        self.btn_copy_doc.pack(side="right", padx=2)

        btn_open_edufine_doc = SecondaryButton(pre_head, text="에듀파인 기안기 열기", command=lambda: self._trigger_login("edufine", "open"))
        btn_open_edufine_doc.pack(side="right", padx=2)

        a4_outer = tk.Frame(c_pre, bg=Colors.CHIP_BG, padx=16, pady=16)
        a4_outer.pack(fill="both", expand=True)

        self.a4_paper = tk.Frame(a4_outer, bg=Colors.CARD_BG, relief="solid", bd=1, padx=20, pady=20)
        self.a4_paper.pack(fill="both", expand=True)

        self.empty_doc_state = EmptyState(
            self.a4_paper,
            title="기안문 생성 대기 중",
            description="1. 좌측에서 공문 유형 선택  →  2. 핵심 일정 및 계획 기술  →  3. [기안문 생성] 클릭\n작성된 기안문은 A4 공문서 규격 서식으로 이곳에 표시됩니다.",
            action_text="기안문 생성 실행",
            on_action=self._generate_official_document,
        )
        self.empty_doc_state.pack(fill="both", expand=True)

        self.txt_doc_result = tk.Text(
            self.a4_paper,
            font=Fonts.A4_TEXT,
            bg="#070D1A",
            fg="#FFFFFF",
            insertbackground=Colors.PRIMARY,
            selectbackground=Colors.PRIMARY,
            selectforeground="#050811",
            relief="flat",
            wrap="word",
            padx=8,
            pady=8,
        )

        self.lbl_doc_meta = tk.Label(c_pre, text="대기 중 | 0자", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG)
        self.lbl_doc_meta.pack(anchor="w", pady=(6, 0))

    def _update_doc_point_count(self, event=None):
        txt = self.txt_doc_points.get("1.0", "end-1c")
        self.lbl_content_count.configure(text=f"{len(txt)}자")

    def _load_doc_sample(self, kind: str):
        if kind == "방과후":
            self.entry_doc_title.delete(0, "end")
            self.entry_doc_title.insert(0, "2026학년도 1학기 방과후학교 프로그램 운영 계획")
            self.txt_doc_points.delete("1.0", "end")
            self.txt_doc_points.insert("1.0", "• 운영기간: 2026. 03. 15. ~ 2026. 07. 10.\n• 대상: 1~3학년 희망 학생\n• 개설 강좌: 국어, 영어, 수학 등 총 6개 강좌\n• 강사비 및 수강료: 교육청 지원금 활용\n• 행정사항: 수강 신청 및 강사 채용 공고")
        elif kind == "체험학습":
            self.entry_doc_title.delete(0, "end")
            self.entry_doc_title.insert(0, "2026학년도 1학기 학급 현장체험학습 추진 계획")
            self.txt_doc_points.delete("1.0", "end")
            self.txt_doc_points.insert("1.0", "• 일시: 2026. 05. 20. (수) 09:00 ~ 16:30\n• 장소: 국립중앙과학관 및 인근 생태공원\n• 대상: 1학년 1반 학생 24명 및 인솔교사 2명\n• 안전관리: 사전 답사 완료, 비상연락망 수립, 학생 안전교육 실시")
        elif kind == "상담주간":
            self.entry_doc_title.delete(0, "end")
            self.entry_doc_title.insert(0, "2026학년도 1학기 학부모 상담주간 운영 계획")
            self.txt_doc_points.delete("1.0", "end")
            self.txt_doc_points.insert("1.0", "• 운영기간: 2026. 03. 24. ~ 2026. 03. 28. (1주간)\n• 방법: 대면 상담 및 야간 전화 상담 병행\n• 내용: 학업, 교우관계, 진로 적성 상담\n• 행정사항: 가정통신문 발송 및 온라인 사전 예약 접수")
        self._update_doc_point_count()
        ToastNotification.show(self, f"'{kind}' 예시 템플릿을 불러왔습니다.")

    # =========================================================================
    # 페이지 6: 학생 명렬표 & 생기부 & 상담일지/위기케어 (신규 기능 3)
    # =========================================================================
    def _build_page_student_ai(self, parent: tk.Frame):
        top_bar = CardFrame(parent, padx=12, pady=8)
        top_bar.pack(fill="x", pady=(0, 10))
        tb_in = top_bar.get_container()

        SecondaryButton(tb_in, text="양식 CSV 다운로드", command=self._download_sample_csv).pack(side="left", padx=4)
        SecondaryButton(tb_in, text="학생 명렬표 CSV 업로드", command=self._upload_roster_csv).pack(side="left", padx=4)
        SecondaryButton(tb_in, text="나이스 등록용 CSV 일괄 내보내기", command=self._export_records_csv).pack(side="left", padx=4)

        self.lbl_student_count = tk.Label(tb_in, text=f"등록 학생: {len(self.students)}명", font=Fonts.SUBTITLE, fg=Colors.PRIMARY, bg=Colors.CARD_BG)
        self.lbl_student_count.pack(side="right", padx=10)

        panes = tk.PanedWindow(parent, orient="horizontal", bg=Colors.BG, sashrelief="flat", bd=0)
        panes.pack(fill="both", expand=True)

        # 좌측: 학생 명렬표 테이블
        card_roster = CardFrame(panes, padx=12, pady=12)
        panes.add(card_roster, minsize=320)
        c_ros = card_roster.get_container()

        tk.Label(c_ros, text="학급 학생 명렬표", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")
        self.tree_students = ttk.Treeview(c_ros, columns=("num", "name", "gender", "role"), show="headings", selectmode="browse")
        self.tree_students.heading("num", text="번호")
        self.tree_students.heading("name", text="이름")
        self.tree_students.heading("gender", text="성별")
        self.tree_students.heading("role", text="역할/특징")
        self.tree_students.column("num", width=45, anchor="center")
        self.tree_students.column("name", width=75, anchor="center")
        self.tree_students.column("gender", width=45, anchor="center")
        self.tree_students.column("role", width=120, anchor="w")
        self.tree_students.pack(fill="both", expand=True, pady=6)
        self.tree_students.bind("<<TreeviewSelect>>", self._on_select_student)
        self.tree_students.bind("<Double-1>", lambda e: self._show_student_records_modal())

        PrimaryButton(c_ros, text="📋 학생 더블클릭 / 누가기록 모달 펼치기", command=self._show_student_records_modal).pack(fill="x", pady=(2, 0))

        # 우측: 생기부 작성 및 위기 징후 상담 케어 패널
        card_gen = CardFrame(panes, padx=16, pady=16)
        panes.add(card_gen, minsize=540)
        c_gen = card_gen.get_container()

        ctrl_row = tk.Frame(c_gen, bg=Colors.CARD_BG)
        ctrl_row.pack(fill="x", pady=(0, 4))

        self.lbl_selected_student = tk.Label(ctrl_row, text="학생을 선택해 주세요.", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG)
        self.lbl_selected_student.pack(side="left")

        # 위기 징후 진단 배지 (신규 기능 3)
        self.lbl_risk_badge = tk.Label(ctrl_row, text="🟢 진단 대기", font=Fonts.TINY, fg=Colors.SUCCESS, bg=Colors.SUCCESS_LIGHT, padx=8, pady=2)
        self.lbl_risk_badge.pack(side="right")

        # 위기 징후 사유 안내
        self.lbl_risk_detail = tk.Label(c_gen, text="위기 징후 상태: 정상", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG)
        self.lbl_risk_detail.pack(anchor="w", pady=(0, 6))

        # 생기부 영역 & 분량
        sub_ctrl = tk.Frame(c_gen, bg=Colors.CARD_BG)
        sub_ctrl.pack(fill="x", pady=(0, 4))
        tk.Label(sub_ctrl, text="영역:", font=Fonts.CAPTION_BOLD, bg=Colors.CARD_BG).pack(side="left")
        self.combo_category = ttk.Combobox(sub_ctrl, values=["행동특성 및 종합의견", "교과 세부능력 및 특기사항", "자율활동", "동아리활동", "진로활동"], width=18, state="readonly")
        self.combo_category.current(0)
        self.combo_category.pack(side="left", padx=(4, 12))
        self.combo_category.bind("<<ComboboxSelected>>", self._on_change_category)

        tk.Label(sub_ctrl, text="분량:", font=Fonts.CAPTION_BOLD, bg=Colors.CARD_BG).pack(side="left")
        self.combo_bytes = ttk.Combobox(sub_ctrl, values=["500자 (약1500B)", "300자 (약900B)", "700자 (약2100B)"], width=13, state="readonly")
        self.combo_bytes.current(0)
        self.combo_bytes.pack(side="left", padx=4)

        SecondaryButton(sub_ctrl, text="🩺 상담 일지 추가", command=self._show_add_counseling_dialog).pack(side="right")

        tk.Label(c_gen, text="일상 관찰 기록 및 특기 키워드 (실시간 자동 저장)", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(4, 2))
        self.txt_student_memo = tk.Text(c_gen, height=3, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, selectbackground=Colors.PRIMARY, selectforeground="#050811", highlightbackground=Colors.BORDER_CYAN, highlightcolor=Colors.PRIMARY, highlightthickness=1, relief="solid", bd=1, padx=10, pady=6, wrap="word")
        self.txt_student_memo.pack(fill="x", pady=(0, 6))
        self.txt_student_memo.bind("<KeyRelease>", self._on_memo_changed)

        gen_action_row = tk.Frame(c_gen, bg=Colors.CARD_BG)
        gen_action_row.pack(fill="x", pady=(0, 6))
        self.btn_generate_gemini = PrimaryButton(gen_action_row, text="생기부 생성 (Ctrl+Enter)", command=self._generate_gemini_record)
        self.btn_generate_gemini.pack(side="left")

        self.lbl_gemini_status = tk.Label(gen_action_row, text="", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG)
        self.lbl_gemini_status.pack(side="left", padx=10)

        rec_head = tk.Frame(c_gen, bg=Colors.CARD_BG)
        rec_head.pack(fill="x", pady=(2, 2))
        tk.Label(rec_head, text="공식 생활기록부 문안 (NEIS 규격)", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.lbl_byte_counter = tk.Label(rec_head, text="글자수: 0자 | 바이트: 0B", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg=Colors.CARD_BG)
        self.lbl_byte_counter.pack(side="right")

        self.txt_record_result = tk.Text(c_gen, height=7, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, selectbackground=Colors.PRIMARY, selectforeground="#050811", highlightbackground=Colors.BORDER_CYAN, highlightcolor=Colors.PRIMARY, highlightthickness=1, relief="solid", bd=1, wrap="word", padx=10, pady=8)
        self.txt_record_result.pack(fill="both", expand=True, pady=4)
        self.txt_record_result.bind("<KeyRelease>", self._on_record_text_changed)

        rec_actions = tk.Frame(c_gen, bg=Colors.CARD_BG)
        rec_actions.pack(fill="x", pady=(2, 0))
        SecondaryButton(rec_actions, text="나이스 입력용 복사", command=self._copy_record_to_clipboard).pack(side="left", padx=(0, 6))
        SecondaryButton(rec_actions, text="문안 로컬 저장", command=self._save_current_record).pack(side="left")

    def _show_add_counseling_dialog(self):
        if not self.selected_student_id:
            messagebox.showinfo("안내", "상담 일지를 등록할 학생을 먼저 선택하세요.")
            return
        s = next((st for st in self.students if st["id"] == self.selected_student_id), None)
        if not s:
            return

        dlg = tk.Toplevel(self)
        dlg.title(f"학생 상담 일지 등록 - {s.get('name')}")
        dlg.geometry("480x420")
        dlg.configure(bg=Colors.BG)
        dlg.attributes("-topmost", True)

        card = CardFrame(dlg, padx=16, pady=16)
        card.pack(fill="both", expand=True, padx=12, pady=12)
        c = card.get_container()

        tk.Label(c, text=f"🩺 {s.get('name')} 학생 상담 일지 기록", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 8))

        row1 = tk.Frame(c, bg=Colors.CARD_BG)
        row1.pack(fill="x", pady=4)
        tk.Label(row1, text="상담 일자:", font=Fonts.CAPTION_BOLD, bg=Colors.CARD_BG).pack(side="left")
        e_date = tk.Entry(row1, width=12, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        e_date.insert(0, datetime.now().strftime("%Y-%m-%d"))
        e_date.pack(side="left", padx=(6, 12))

        tk.Label(row1, text="영역:", font=Fonts.CAPTION_BOLD, bg=Colors.CARD_BG).pack(side="left")
        c_cat = ttk.Combobox(row1, values=["교우관계", "학업진로", "정서심리", "출결건강", "가정환경"], width=12, state="readonly")
        c_cat.current(0)
        c_cat.pack(side="left", padx=4)

        tk.Label(c, text="상담 주제 / 주요 호소 내용:", font=Fonts.CAPTION_BOLD, bg=Colors.CARD_BG).pack(anchor="w", pady=(6, 2))
        e_topic = tk.Entry(c, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        e_topic.insert(0, "친구 관계 갈등 및 스트레스 호소")
        e_topic.pack(fill="x", pady=(0, 6), ipady=3)

        tk.Label(c, text="상세 상담 기록 및 관찰 내용:", font=Fonts.CAPTION_BOLD, bg=Colors.CARD_BG).pack(anchor="w", pady=(4, 2))
        t_content = tk.Text(c, height=6, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, selectbackground=Colors.PRIMARY, selectforeground="#050811", highlightbackground=Colors.BORDER_CYAN, highlightthickness=1, relief="solid", bd=1, padx=8, pady=8, wrap="word")
        t_content.insert("1.0", "최근 친구들과의 사소한 오해로 마음이 많이 불안하고 두통을 자주 호소함. 가정에서도 대화가 줄어 힘들다고 함.")
        t_content.pack(fill="both", expand=True, pady=(0, 6))

        def _save():
            topic = e_topic.get().strip()
            content = t_content.get("1.0", "end-1c").strip()
            if not topic or not content:
                messagebox.showwarning("입력 필요", "주제와 내용을 모두 입력하세요.")
                return
            counseling_manager.add_counseling_record(self.selected_student_id, e_date.get().strip(), c_cat.get(), topic, content)
            dlg.destroy()
            ToastNotification.show(self, "상담 일지가 등록되었으며 위기 징후를 재분석했습니다.")
            self._update_student_risk_assessment(s)

        PrimaryButton(c, text="상담 일지 저장 및 위기 징후 분석", command=_save).pack(fill="x", pady=(6, 0))

    def _update_student_risk_assessment(self, student_obj):
        timeline = counseling_manager.get_student_timeline(student_obj["id"])
        risk = counseling_manager.analyze_risk_signs(student_obj, timeline)

        color_map = {"RED": Colors.DANGER, "YELLOW": Colors.WARNING, "GREEN": Colors.SUCCESS}
        bg_map = {"RED": Colors.DANGER_LIGHT, "YELLOW": Colors.WARNING_LIGHT, "GREEN": Colors.SUCCESS_LIGHT}

        self.lbl_risk_badge.configure(
            text=risk["badge_text"],
            fg=color_map.get(risk["level"], Colors.SUCCESS),
            bg=bg_map.get(risk["level"], Colors.SUCCESS_LIGHT)
        )
        self.lbl_risk_detail.configure(text=" | ".join(risk["reasons"]))

    # =========================================================================
    # 페이지 8: 모두의 복붙 (창순기획) - 나이스 생기부 엑셀 복사/붙여넣기 자동화
    # =========================================================================
    def _build_page_bokbut(self, parent: tk.Frame):
        panes = tk.PanedWindow(parent, orient="horizontal", bg=Colors.BG, sashrelief="flat", bd=0)
        panes.pack(fill="both", expand=True)

        # 좌측 패널: 클립보드 데이터 관리 및 엑셀 파싱 테이블
        card_data = CardFrame(panes, padx=16, pady=16)
        panes.add(card_data, minsize=460)
        c_d = card_data.get_container()

        tk.Label(c_d, text="📋 엑셀 데이터 불러오기 & 파싱", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_d, text="엑셀에서 복사(Ctrl+C)한 뒤 아래 버튼을 누르면 행/열이 자동 파싱됩니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 10))

        btn_row = tk.Frame(c_d, bg=Colors.CARD_BG)
        btn_row.pack(fill="x", pady=(0, 10))

        PrimaryButton(btn_row, text="📋 클립보드 엑셀 가져오기", command=self._bokbut_load_clipboard).pack(side="left", padx=(0, 6))
        SecondaryButton(btn_row, text="💡 샘플 5명 불러오기", command=self._bokbut_load_sample).pack(side="left", padx=4)
        GhostButton(btn_row, text="🗑 비우기", command=self._bokbut_clear_data).pack(side="right")

        # 데이터 요약 배지
        badge_frame = tk.Frame(c_d, bg=Colors.CHIP_BG, padx=12, pady=8)
        badge_frame.pack(fill="x", pady=(0, 10))
        self.lbl_bokbut_summary = tk.Label(badge_frame, text="로드된 데이터가 없습니다. (클립보드에서 가져오세요)", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CHIP_BG)
        self.lbl_bokbut_summary.pack(anchor="w")

        # 미리보기 Treeview
        tk.Label(c_d, text="파싱된 엑셀 데이터 미리보기 (1열이 주 복사 대상)", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 4))
        self.tree_bokbut = ttk.Treeview(c_d, columns=("idx", "c1", "c2", "c3"), show="headings", height=12)
        self.tree_bokbut.heading("idx", text="행")
        self.tree_bokbut.heading("c1", text="1열 (복사 대상)")
        self.tree_bokbut.heading("c2", text="2열")
        self.tree_bokbut.heading("c3", text="3열")
        self.tree_bokbut.column("idx", width=45, anchor="center")
        self.tree_bokbut.column("c1", width=220, anchor="w")
        self.tree_bokbut.column("c2", width=90, anchor="w")
        self.tree_bokbut.column("c3", width=90, anchor="w")
        self.tree_bokbut.pack(fill="both", expand=True)

        # 우측 패널: 나이스 붙여넣기 매크로 제어 및 안전 킬스위치
        card_ctrl = CardFrame(panes, padx=16, pady=16)
        panes.add(card_ctrl, minsize=480)
        c_c = card_ctrl.get_container()

        tk.Label(c_c, text="🚀 나이스 생기부 자동 붙여넣기 제어", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_c, text="원클릭으로 학생별 서술형 내용을 순차적으로 입력하고 다음 칸으로 이동합니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 12))

        # 1. 이동 방식 선택 (탭 횟수 직접 입력 및 아래 방향키 옵션)
        mode_box = tk.Frame(c_c, bg=Colors.CHIP_BG, padx=12, pady=10, relief="solid", bd=1)
        mode_box.pack(fill="x", pady=(0, 10))

        tk.Label(mode_box, text="1. 나이스 셀 이동 방식 (Tab 횟수 직접 지정)", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg=Colors.CHIP_BG).pack(anchor="w", pady=(0, 6))

        tab_row = tk.Frame(mode_box, bg=Colors.CHIP_BG)
        tab_row.pack(fill="x", pady=2)
        tk.Label(tab_row, text="복붙(Ctrl+V) 후 Tab 키 반복 횟수:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CHIP_BG).pack(side="left")

        self.spin_tab_count = tk.Spinbox(
            tab_row,
            from_=1,
            to=20,
            width=4,
            font=Fonts.CAPTION_BOLD,
            bg="#070D1A",
            fg="#FFFFFF",
            insertbackground=Colors.PRIMARY,
            justify="center",
            relief="solid",
            bd=1
        )
        self.spin_tab_count.delete(0, "end")
        self.spin_tab_count.insert(0, "1")
        self.spin_tab_count.pack(side="left", padx=8)

        tk.Label(tab_row, text="회 (생기부 서술형 추천: 1회 / 확인버튼 통과: 2회)", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CHIP_BG).pack(side="left")

        self.var_use_down = tk.BooleanVar(value=False)
        chk_down = tk.Checkbutton(
            mode_box,
            text="Tab 대신 아래 방향키(↓ Down)로 이동 (나이스 그리드/표 서식)",
            variable=self.var_use_down,
            font=Fonts.CAPTION,
            fg=Colors.TEXT,
            bg=Colors.CHIP_BG,
            selectcolor="#070D1A",
            activebackground=Colors.CHIP_BG,
            activeforeground="#00F0FF"
        )
        chk_down.pack(anchor="w", pady=(4, 0))

        # 2. 지연 시간(딜레이) 설정
        row_delay = tk.Frame(c_c, bg=Colors.CARD_BG)
        row_delay.pack(fill="x", pady=(0, 12))
        tk.Label(row_delay, text="2. 입력 간격(지연시간):", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.combo_bokbut_delay = ttk.Combobox(
            row_delay,
            values=["0.15초 (초고속)", "0.25초 (빠름)", "0.35초 (추천 - 안정적)", "0.50초 (학교망 지연 대비)", "0.80초 (안전 모드)"],
            state="readonly",
            width=24
        )
        self.combo_bokbut_delay.current(2)
        self.combo_bokbut_delay.pack(side="left", padx=8)

        # 3. 안전 제어 (Kill Switch) 알림 카드
        kill_card = tk.Frame(c_c, bg=Colors.DANGER_LIGHT, padx=12, pady=10, relief="flat")
        kill_card.pack(fill="x", pady=(0, 14))
        tk.Label(kill_card, text="🛡️ 안전 매크로 제어 (Kill Switch 긴급 중단)", font=Fonts.CAPTION_BOLD, fg=Colors.DANGER, bg=Colors.DANGER_LIGHT).pack(anchor="w")
        tk.Label(
            kill_card,
            text="• [시작] 클릭 시 3초 준비 카운트다운이 진행됩니다.\n• 3초 안에 나이스 창의 첫 번째 학생 입력칸을 클릭해 두세요.\n• 작동 중 언제든 [ESC] 키를 누르면 즉시 0.01초 만에 비상 중단됩니다.",
            font=Fonts.TINY,
            fg=Colors.TEXT,
            bg=Colors.DANGER_LIGHT,
            justify="left"
        ).pack(anchor="w", pady=(2, 0))

        # 실행 버튼 그룹
        btn_action_box = tk.Frame(c_c, bg=Colors.CARD_BG)
        btn_action_box.pack(fill="x", pady=(0, 14))

        self.btn_bokbut_start = PrimaryButton(btn_action_box, text="🚀 모두의 복붙 시작 (3초 카운트다운)", command=self._bokbut_start_macro)
        self.btn_bokbut_start.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.btn_bokbut_stop = SecondaryButton(btn_action_box, text="⏹ 긴급 중단 (ESC)", command=self._bokbut_stop_macro)
        self.btn_bokbut_stop.pack(side="right")

        # 진행률 및 카운트다운 게이지
        status_box = tk.Frame(c_c, bg=Colors.CHIP_BG, padx=14, pady=12)
        status_box.pack(fill="x", pady=(0, 8))

        self.lbl_bokbut_status = tk.Label(status_box, text="대기 중 - 엑셀 데이터를 가져온 후 시작을 누르세요.", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CHIP_BG)
        self.lbl_bokbut_status.pack(anchor="w", pady=(0, 6))

        self.progress_bokbut = ttk.Progressbar(status_box, orient="horizontal", mode="determinate")
        self.progress_bokbut.pack(fill="x", pady=(0, 6))

        self.lbl_bokbut_detail = tk.Label(status_box, text="진행률: 0%", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CHIP_BG)
        self.lbl_bokbut_detail.pack(anchor="w")

    def _bokbut_load_clipboard(self):
        """클립보드에서 엑셀 복사 데이터 가져오기"""
        data = self.bokbut_engine.parse_clipboard()
        self._bokbut_render_tree()
        summary = self.bokbut_engine.get_summary()
        if summary["is_empty"]:
            ToastNotification.show(self, "클립보드에 엑셀 데이터가 없습니다. 먼저 엑셀에서 복사(Ctrl+C)하세요.")
        else:
            ToastNotification.show(self, f"총 {summary['total_rows']}행({summary['max_cols']}열)의 엑셀 데이터를 불러왔습니다.")

    def _bokbut_load_sample(self):
        """테스트용 생기부 샘플 데이터 로드"""
        self.bokbut_engine.parse_clipboard(bokbut_manager.SAMPLE_BOKBUT_DATA)
        self._bokbut_render_tree()
        ToastNotification.show(self, "샘플 학생 5명의 생기부 데이터를 불러왔습니다.")

    def _bokbut_clear_data(self):
        """데이터 비우기"""
        self.bokbut_engine.raw_data = []
        self._bokbut_render_tree()
        ToastNotification.show(self, "데이터가 비워졌습니다.")

    def _bokbut_render_tree(self):
        """파싱된 데이터를 트리뷰에 렌더링"""
        for item in self.tree_bokbut.get_children():
            self.tree_bokbut.delete(item)

        rows = self.bokbut_engine.raw_data
        summary = self.bokbut_engine.get_summary()

        if summary["is_empty"]:
            self.lbl_bokbut_summary.configure(text="로드된 데이터가 없습니다. (클립보드에서 가져오세요)", fg=Colors.TEXT_MUTED)
            self.lbl_bokbut_status.configure(text="대기 중 - 엑셀 데이터를 가져온 후 시작을 누르세요.")
            self.progress_bokbut["value"] = 0
            self.lbl_bokbut_detail.configure(text="진행률: 0%")
            return

        self.lbl_bokbut_summary.configure(
            text=f"✅ 감지됨: 총 {summary['total_rows']}행 · {summary['max_cols']}열 (총 {summary['total_cells']}개 셀)",
            fg=Colors.PRIMARY
        )

        for idx, row in enumerate(rows, start=1):
            # 행에서 가장 긴 텍스트(보통 생기부 내용)가 1열에 오도록 하거나 기본 순서로 표시
            c1 = row[0] if len(row) > 0 else ""
            c2 = row[1] if len(row) > 1 else ""
            c3 = row[2] if len(row) > 2 else ""
            # 만약 3열 이상이고 3열이 서술형 긴 문장이면 교체 표시
            if len(row) >= 3 and len(c3) > len(c1):
                c1, c2, c3 = c3, f"{c1}번", c2

            self.tree_bokbut.insert("", "end", values=(idx, c1, c2, c3))

    def _bokbut_start_macro(self):
        """매크로 시작 핸들러"""
        if self.bokbut_engine.is_running:
            return

        summary = self.bokbut_engine.get_summary()
        if summary["is_empty"]:
            ToastNotification.show(self, "붙여넣을 엑셀 데이터가 없습니다. 먼저 데이터를 불러오세요.")
            return

        # 이동 방식: 숫자 탭 횟수 및 Down 방향키 여부
        try:
            tab_cnt = int(self.spin_tab_count.get().strip())
            if tab_cnt < 1:
                tab_cnt = 1
        except Exception:
            tab_cnt = 1
        use_down = self.var_use_down.get()
        mode = "DOWN_1" if use_down else f"TAB_{tab_cnt}"

        # 지연시간 매핑
        delay_idx = self.combo_bokbut_delay.current()
        delay_vals = [0.15, 0.25, 0.35, 0.50, 0.80]
        delay_sec = delay_vals[delay_idx] if 0 <= delay_idx < len(delay_vals) else 0.35

        self.btn_bokbut_start.configure(state="disabled")
        self.progress_bokbut["maximum"] = summary["total_rows"]
        self.progress_bokbut["value"] = 0

        def _on_tick(countdown: int):
            self.after(0, lambda: self._update_bokbut_tick(countdown))

        def _on_progress(cur: int, total: int, text_preview: str):
            self.after(0, lambda: self._update_bokbut_progress(cur, total, text_preview))

        def _on_finished(success: bool, msg: str):
            self.after(0, lambda: self._update_bokbut_finished(success, msg))

        success = self.bokbut_engine.start_macro(
            tab_count=tab_cnt,
            use_down=use_down,
            mode=mode,
            delay_sec=delay_sec,
            countdown_sec=3,
            on_tick=_on_tick,
            on_progress=_on_progress,
            on_finished=_on_finished
        )
        if not success:
            self.btn_bokbut_start.configure(state="normal")

    def _bokbut_stop_macro(self):
        """매크로 긴급 중지"""
        if self.bokbut_engine.is_running:
            self.bokbut_engine.stop_macro()
            self.lbl_bokbut_status.configure(text="⏹ 긴급 중지 요청됨... 즉시 정지합니다.", fg=Colors.DANGER)

    def _update_bokbut_tick(self, countdown: int):
        if countdown > 0:
            self.lbl_bokbut_status.configure(
                text=f"⏰ {countdown}초 후 시작됩니다! 나이스 화면의 첫 번째 입력칸을 클릭하세요!",
                fg=Colors.DANGER
            )
        else:
            self.lbl_bokbut_status.configure(
                text="🚀 모두의 복붙 작동 중... (ESC를 누르면 즉시 멈춥니다)",
                fg=Colors.PRIMARY
            )

    def _update_bokbut_progress(self, cur: int, total: int, text_preview: str):
        pct = int((cur / total) * 100) if total > 0 else 0
        self.progress_bokbut["value"] = cur
        self.lbl_bokbut_detail.configure(
            text=f"진행: {cur} / {total}명 ({pct}%) | 입력 내용: {text_preview}"
        )

    def _update_bokbut_finished(self, success: bool, msg: str):
        self.btn_bokbut_start.configure(state="normal")
        if success:
            self.lbl_bokbut_status.configure(text=f"🎉 {msg}", fg=Colors.SUCCESS)
            ToastNotification.show(self, msg)
        else:
            self.lbl_bokbut_status.configure(text=f"⚠️ {msg}", fg=Colors.DANGER)
            ToastNotification.show(self, msg)


    # =========================================================================
    # 페이지 7: 문서 · 결재 관리
    # =========================================================================
    def _build_page_approval(self, parent: tk.Frame):
        panes = tk.PanedWindow(parent, orient="horizontal", bg=Colors.BG, sashrelief="flat", bd=0)
        panes.pack(fill="both", expand=True)

        card_left = CardFrame(panes, padx=16, pady=16)
        panes.add(card_left, minsize=440)
        c_l = card_left.get_container()

        tk.Label(c_l, text="에듀파인 · 나이스 직행 바로가기", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_l, text="인증서 자동 로그인을 통해 목표 화면으로 즉시 연결합니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 10))

        btn_grid = tk.Frame(c_l, bg=Colors.CARD_BG)
        btn_grid.pack(fill="x", pady=(0, 16))

        SecondaryButton(btn_grid, text="📑 문서등록대장", command=lambda: self._trigger_login("edufine", "open")).grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        SecondaryButton(btn_grid, text="📬 공람대기 문서함", command=lambda: self._trigger_login("edufine", "cnrs")).grid(row=0, column=1, sticky="nsew", padx=4, pady=4)
        SecondaryButton(btn_grid, text="🏝️ 근무상황(연가/출장)", command=lambda: self._trigger_login("neis", "open")).grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        SecondaryButton(btn_grid, text="⚡ 세션 유지 (데우기)", command=lambda: automation_launcher.launch_warm_sessions(lambda msg: ToastNotification.show(self, msg))).grid(row=1, column=1, sticky="nsew", padx=4, pady=4)
        SecondaryButton(btn_grid, text="📊 교데통 (교육데이터통합포털 직행)", command=lambda: self._trigger_login("gyodetong", "open")).grid(row=2, column=0, columnspan=2, sticky="nsew", padx=4, pady=4)
        btn_grid.columnconfigure(0, weight=1)
        btn_grid.columnconfigure(1, weight=1)

        # -------------------------------------------------------------
        # 에듀파인 결재선 자동 생성 & 연동 (신규 기능)
        # -------------------------------------------------------------
        tk.Label(c_l, text="⚡ 에듀파인 결재선 자동 생성기", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w", pady=(10, 4))
        tk.Label(c_l, text="결재선 명칭과 결재자/유형(협조, 검토, 결재)을 입력하면 에듀파인에 자동으로 넣어줍니다.", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 8))

        form_box = tk.Frame(c_l, bg="#08172E", padx=10, pady=10, highlightbackground=Colors.BORDER_CYAN, highlightthickness=1)
        form_box.pack(fill="x", pady=(0, 8))

        row_name = tk.Frame(form_box, bg="#08172E")
        row_name.pack(fill="x", pady=2)
        tk.Label(row_name, text="결재선 명칭:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#08172E").pack(side="left")
        self.entry_appr_preset_name = tk.Entry(row_name, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=22)
        self.entry_appr_preset_name.insert(0, "기본 교무결재선")
        self.entry_appr_preset_name.pack(side="left", padx=6, ipady=2)

        # 결재자 추가 행: 이름, 유형 (협조, 검토, 결재)
        row_add = tk.Frame(form_box, bg="#08172E")
        row_add.pack(fill="x", pady=4)
        tk.Label(row_add, text="결재자:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#08172E").pack(side="left")
        self.entry_appr_member = tk.Entry(row_add, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=10)
        self.entry_appr_member.pack(side="left", padx=4, ipady=2)

        tk.Label(row_add, text="유형:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#08172E").pack(side="left", padx=(4, 2))
        self.combo_appr_type = ttk.Combobox(row_add, values=["검토", "협조", "결재", "기안"], width=6, state="readonly")
        self.combo_appr_type.set("검토")
        self.combo_appr_type.pack(side="left", padx=2)

        SecondaryButton(row_add, text="➕ 추가", command=self._add_appr_step).pack(side="left", padx=4)

        # 현재 작성 중인 결재선 단계 목록
        self.tree_appr_steps = ttk.Treeview(form_box, columns=("step", "name", "type"), show="headings", height=4)
        self.tree_appr_steps.heading("step", text="순서")
        self.tree_appr_steps.heading("name", text="결재자 성명")
        self.tree_appr_steps.heading("type", text="결재 유형")
        self.tree_appr_steps.column("step", width=45, anchor="center")
        self.tree_appr_steps.column("name", width=120, anchor="w")
        self.tree_appr_steps.column("type", width=75, anchor="center")
        self.tree_appr_steps.pack(fill="x", pady=4)

        btn_appr_box = tk.Frame(form_box, bg="#08172E")
        btn_appr_box.pack(fill="x", pady=(2, 0))
        GhostButton(btn_appr_box, text="단계 비우기", command=self._clear_appr_steps).pack(side="left")
        PrimaryButton(btn_appr_box, text="💾 결재선 저장 및 에듀파인 연동", command=self._save_appr_preset).pack(side="right")

        card_right = CardFrame(panes, padx=16, pady=16)
        panes.add(card_right, minsize=460)
        c_r = card_right.get_container()

        tk.Label(c_r, text="실시간 로그인 처리 로그", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")
        self.txt_login_log = tk.Text(c_r, height=6, font=Fonts.CODE, bg=Colors.NAVY, fg="#38bdf8", relief="flat", padx=10, pady=8, wrap="word")
        self.txt_login_log.pack(fill="x", pady=(4, 10))
        self.txt_login_log.insert("end", "[시스템 준비 완료]\n원클릭 자동 로그인이 대기 중입니다.\n")

        tk.Label(c_r, text="나의 결재선 프리셋 (에듀파인 자동 연동)", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")
        self.tree_approval = ttk.Treeview(c_r, columns=("name", "info"), show="headings", height=7)
        self.tree_approval.heading("name", text="결재선 명칭")
        self.tree_approval.heading("info", text="결재 경로 / 비고")
        self.tree_approval.column("name", width=140, anchor="w")
        self.tree_approval.column("info", width=260, anchor="w")
        self.tree_approval.pack(fill="both", expand=True, pady=4)

        act_box = tk.Frame(c_r, bg=Colors.CARD_BG)
        act_box.pack(fill="x", pady=(4, 0))
        PrimaryButton(act_box, text="⚡ 선택 결재선 에듀파인에 자동 반영", command=self._apply_appr_preset_to_edufine).pack(side="left", padx=(0, 4))
        GhostButton(act_box, text="🗑 삭제", command=self._delete_appr_preset).pack(side="right")

    # =========================================================================
    # 페이지 8: 스마트 메모 & Gmail
    # =========================================================================
    def _build_page_memo_mail(self, parent: tk.Frame):
        panes = tk.PanedWindow(parent, orient="horizontal", bg=Colors.BG, sashrelief="flat", bd=0)
        panes.pack(fill="both", expand=True)

        card_memo = CardFrame(panes, padx=16, pady=16)
        panes.add(card_memo, minsize=420)
        c_m = card_memo.get_container()

        tk.Label(c_m, text="📝 스마트 교직 메모 (로컬 안전 저장)", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_m, text="작성한 모든 메모는 내 컴퓨터(로컬)에 실시간 안전하게 자동 보관됩니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 8))

        # 기본 로컬 저장 & 옵시디언 그래프 툴바
        local_bar = tk.Frame(c_m, bg=Colors.CARD_BG)
        local_bar.pack(fill="x", pady=(0, 6))

        PrimaryButton(local_bar, text="➕ 새 메모", command=self._new_memo).pack(side="left", padx=(0, 4))
        PrimaryButton(local_bar, text="💾 메모 저장 (누적)", command=self._save_local_memo_explicit).pack(side="left", padx=(0, 4))
        GhostButton(local_bar, text="선택 삭제", fg=Colors.DANGER, command=self._delete_selected_memo).pack(side="left", padx=2)
        SecondaryButton(local_bar, text="📂 .md 내보내기", command=self._export_local_memo_md).pack(side="left", padx=2)
        SecondaryButton(local_bar, text="🔮 옵시디언 그래프 뷰", command=self._open_obsidian_graph_dialog).pack(side="right")

        # 본문 영역: 좌측 누적 메모 목록(Treeview) + 우측 편집기
        body_frame = tk.Frame(c_m, bg=Colors.CARD_BG)
        body_frame.pack(fill="both", expand=True, pady=(2, 6))

        # 좌측 누적 메모 목록
        list_frame = tk.Frame(body_frame, bg=Colors.CARD_BG, width=210)
        list_frame.pack(side="left", fill="y", padx=(0, 8))
        list_frame.pack_propagate(False)

        tk.Label(list_frame, text="📜 누적 메모 목록", font=Fonts.TINY_BOLD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 4))

        tree_m_box = tk.Frame(list_frame, bg=Colors.CARD_BG)
        tree_m_box.pack(fill="both", expand=True)

        self.tree_memos = ttk.Treeview(tree_m_box, columns=("date", "title"), show="headings", height=8)
        self.tree_memos.heading("date", text="날짜")
        self.tree_memos.heading("title", text="제목")
        self.tree_memos.column("date", width=55, anchor="center")
        self.tree_memos.column("title", width=140, anchor="w")

        m_scroll = ttk.Scrollbar(tree_m_box, orient="vertical", command=self.tree_memos.yview)
        self.tree_memos.configure(yscrollcommand=m_scroll.set)
        self.tree_memos.pack(side="left", fill="both", expand=True)
        m_scroll.pack(side="right", fill="y")
        self.tree_memos.bind("<<TreeviewSelect>>", self._on_memo_selected)

        # 우측 메모 편집기 (제목 + 내용 + 태그 안내)
        editor_frame = tk.Frame(body_frame, bg=Colors.CARD_BG)
        editor_frame.pack(side="left", fill="both", expand=True)

        title_row = tk.Frame(editor_frame, bg=Colors.CARD_BG)
        title_row.pack(fill="x", pady=(0, 4))
        tk.Label(title_row, text="제목:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.entry_memo_title = tk.Entry(title_row, font=Fonts.CAPTION, bg="#08101E", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        self.entry_memo_title.pack(side="left", fill="x", expand=True, padx=(4, 0), ipady=2)

        self.txt_quick_memo = tk.Text(editor_frame, font=Fonts.BODY, bg="#08101E", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="flat", padx=12, pady=12, wrap="word")
        self.txt_quick_memo.pack(fill="both", expand=True, pady=(2, 4))
        self.txt_quick_memo.bind("<KeyRelease>", self._on_quick_memo_changed)

        tk.Label(
            editor_frame,
            text="💡 #태그 (예: #수업, #학급, #상담, #행정)를 입력하면 옵시디언 지식 그래프에 자동 연결됩니다.",
            font=Fonts.TINY,
            fg=Colors.TEXT_MUTED,
            bg=Colors.CARD_BG
        ).pack(anchor="w")

        # 추가 기능: 이메일 발송 (선택형 확장 바)
        mail_frame = tk.Frame(c_m, bg="#0A1628", padx=10, pady=6, relief="solid", bd=1)
        mail_frame.pack(fill="x", pady=(2, 0))

        tk.Label(mail_frame, text="✉️ [부가 기능] Gmail 발송:", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#0A1628").pack(side="left", padx=(0, 4))
        self.entry_gmail_to = tk.Entry(mail_frame, font=Fonts.TINY, bg="#08101E", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1, width=22)
        self.entry_gmail_to.insert(0, self.cfg.get("gmail_recipient", ""))
        self.entry_gmail_to.pack(side="left", fill="x", expand=True, padx=(0, 4), ipady=2)

        SecondaryButton(mail_frame, text="발송", command=self._send_memo_via_gmail).pack(side="right")

        card_todo = CardFrame(panes, padx=16, pady=16)
        panes.add(card_todo, minsize=420)
        c_t = card_todo.get_container()

        tk.Label(c_t, text="교직 업무 체크리스트 (Todo)", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_t, text="더블클릭으로 완료 체크를 토글할 수 있습니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 10))

        add_row = tk.Frame(c_t, bg=Colors.CARD_BG)
        add_row.pack(fill="x", pady=(0, 8))
        self.entry_new_todo = tk.Entry(add_row, font=Fonts.CAPTION, bg="#08101E", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        self.entry_new_todo.pack(side="left", fill="x", expand=True, padx=(0, 6), ipady=3)
        self.entry_new_todo.bind("<Return>", lambda e: self._add_todo_item())
        SecondaryButton(add_row, text="추가", command=self._add_todo_item).pack(side="right")

        self.tree_todo = ttk.Treeview(c_t, columns=("done", "text", "date"), show="headings", height=12)
        self.tree_todo.heading("done", text="상태")
        self.tree_todo.heading("text", text="할 일 내용")
        self.tree_todo.heading("date", text="등록일")
        self.tree_todo.column("done", width=60, anchor="center")
        self.tree_todo.column("text", width=260, anchor="w")
        self.tree_todo.column("date", width=80, anchor="center")
        self.tree_todo.pack(fill="both", expand=True, pady=4)
        self.tree_todo.bind("<Double-1>", self._toggle_selected_todo)

        todo_bottom = tk.Frame(c_t, bg=Colors.CARD_BG)
        todo_bottom.pack(fill="x", pady=(6, 0))
        SecondaryButton(todo_bottom, text="선택 완료 토글", command=self._toggle_selected_todo).pack(side="left", padx=(0, 4))
        GhostButton(todo_bottom, text="선택 항목 삭제", fg=Colors.DANGER, command=self._delete_selected_todo).pack(side="right")

    # =========================================================================
    # 페이지 9: 나이스 연동 월간 학사 캘린더 (달력 격자 뷰 & 직접 일정 등록)
    # =========================================================================
    def _build_page_calendar(self, parent: tk.Frame):
        now = datetime.now()
        self.cal_year = now.year
        self.cal_month = now.month
        self.cal_selected_date = now.strftime("%Y-%m-%d")

        card = CardFrame(parent, padx=14, pady=12)
        card.pack(fill="both", expand=True)
        c = card.get_container()

        # 상단 네비게이션 헤더
        cal_head = tk.Frame(c, bg=Colors.CARD_BG)
        cal_head.pack(fill="x", pady=(0, 8))

        nav_left = tk.Frame(cal_head, bg=Colors.CARD_BG)
        nav_left.pack(side="left")

        SecondaryButton(nav_left, text="◀ 이전달", command=lambda: self._change_cal_month(-1)).pack(side="left", padx=2)
        self.lbl_cal_month = tk.Label(nav_left, text="", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG, width=14)
        self.lbl_cal_month.pack(side="left", padx=6)
        SecondaryButton(nav_left, text="다음달 ▶", command=lambda: self._change_cal_month(1)).pack(side="left", padx=2)
        GhostButton(nav_left, text="오늘", command=self._go_today_cal).pack(side="left", padx=6)

        # 우측 액션
        nav_right = tk.Frame(cal_head, bg=Colors.CARD_BG)
        nav_right.pack(side="right")
        SecondaryButton(nav_right, text="🔄 학사일정 새로고침", command=self._refresh_calendar_view).pack(side="left", padx=4)
        PrimaryButton(nav_right, text="➕ 선택한 날짜에 일정 추가", command=self._show_add_event_for_selected_date).pack(side="left", padx=4)

        # 메인 좌우 분할
        panes = tk.PanedWindow(c, orient="horizontal", bg=Colors.BG, sashrelief="flat", bd=0)
        panes.pack(fill="both", expand=True)

        # 좌측: 월간 달력 격자 (Grid)
        self.frm_cal_grid = tk.Frame(panes, bg="#050811")
        panes.add(self.frm_cal_grid, minsize=680)

        # 우측: 선택 날짜 일정 목록 & 상세 관리
        card_detail = CardFrame(panes, padx=12, pady=12)
        panes.add(card_detail, minsize=320)
        c_det = card_detail.get_container()

        self.lbl_cal_detail_date = tk.Label(c_det, text="선택된 날짜 일정", font=Fonts.BODY_BOLD, fg=Colors.PRIMARY, bg=Colors.CARD_BG)
        self.lbl_cal_detail_date.pack(anchor="w", pady=(0, 6))

        self.tree_day_events = ttk.Treeview(c_det, columns=("type", "title"), show="headings", height=12)
        self.tree_day_events.heading("type", text="구분")
        self.tree_day_events.heading("title", text="일정 내용")
        self.tree_day_events.column("type", width=80, anchor="center")
        self.tree_day_events.column("title", width=190, anchor="w")
        self.tree_day_events.pack(fill="both", expand=True, pady=(0, 8))

        btn_det_row = tk.Frame(c_det, bg=Colors.CARD_BG)
        btn_det_row.pack(fill="x")
        GhostButton(btn_det_row, text="선택 일정 삭제 (사용자 일정)", fg=Colors.DANGER, command=self._delete_selected_day_event).pack(side="left")

        # 트리뷰 더미(기존 호환성)
        self.tree_calendar = self.tree_day_events

        self._render_month_calendar()

    def _change_cal_month(self, delta: int):
        self.cal_month += delta
        if self.cal_month < 1:
            self.cal_month = 12
            self.cal_year -= 1
        elif self.cal_month > 12:
            self.cal_month = 1
            self.cal_year += 1
        self._render_month_calendar()

    def _go_today_cal(self):
        now = datetime.now()
        self.cal_year = now.year
        self.cal_month = now.month
        self.cal_selected_date = now.strftime("%Y-%m-%d")
        self._render_month_calendar()

    def _refresh_calendar_view(self):
        self._refresh_combined_calendar()
        self._render_month_calendar()

    def _render_month_calendar(self):
        """홈 대시보드 나이스 학사일정과 결합된 월간 달력 격자 렌더링"""
        import calendar as pycal
        for w in self.frm_cal_grid.winfo_children():
            w.destroy()

        self.lbl_cal_month.configure(text=f"{self.cal_year}년 {self.cal_month:02d}월")

        # 요일 헤더 (일~토)
        day_headers = ["일", "월", "화", "수", "목", "금", "토"]
        day_colors = ["#F87171", "#FFFFFF", "#FFFFFF", "#FFFFFF", "#FFFFFF", "#FFFFFF", "#60A5FA"]

        for col, (dh, col_fg) in enumerate(zip(day_headers, day_colors)):
            lbl_dh = tk.Label(self.frm_cal_grid, text=dh, font=Fonts.CAPTION_BOLD, fg=col_fg, bg="#0A1628", relief="solid", bd=1, pady=4)
            lbl_dh.grid(row=0, column=col, sticky="nsew", padx=1, pady=1)

        # 이번 달의 모든 일정 수집 (나이스 학사일정 + 사용자 등록 일정)
        events_by_date = {}
        # 1. 나이스 학사일정 (cached_schedule)
        for ev in getattr(self, "cached_schedule", []):
            d_str = ev.get("date", "")
            if d_str:
                events_by_date.setdefault(d_str, []).append({
                    "id": ev.get("id", ""),
                    "source": "나이스 학사",
                    "title": ev.get("event", ev.get("title", "")),
                    "color": "#F59E0B"
                })

        # 2. 로컬 사용자 일정 (calendar_manager)
        local_events = calendar_manager.load_local_events()
        for ev in local_events:
            d_str = ev.get("date", "")
            if d_str:
                events_by_date.setdefault(d_str, []).append({
                    "id": ev.get("id", ""),
                    "source": "사용자 일정",
                    "title": ev.get("title", ""),
                    "color": "#38BDF8"
                })

        cal_matrix = pycal.monthcalendar(self.cal_year, self.cal_month)
        today_str = datetime.now().strftime("%Y-%m-%d")

        for row_idx, week in enumerate(cal_matrix, start=1):
            for col_idx, day_num in enumerate(week):
                if day_num == 0:
                    empty_f = tk.Frame(self.frm_cal_grid, bg="#050811", relief="solid", bd=1)
                    empty_f.grid(row=row_idx, column=col_idx, sticky="nsew", padx=1, pady=1)
                    continue

                curr_date_str = f"{self.cal_year:04d}-{self.cal_month:02d}-{day_num:02d}"
                is_today = (curr_date_str == today_str)
                is_selected = (curr_date_str == self.cal_selected_date)

                cell_bg = "#0D233A" if is_selected else ("#09182C" if is_today else "#08101E")
                bd_color = Colors.PRIMARY if (is_selected or is_today) else "#1E293B"

                cell_f = tk.Frame(self.frm_cal_grid, bg=cell_bg, relief="solid", bd=1, highlightbackground=bd_color, highlightthickness=1 if (is_selected or is_today) else 0)
                cell_f.grid(row=row_idx, column=col_idx, sticky="nsew", padx=1, pady=1)

                # 날짜 헤더
                d_color = "#F87171" if col_idx == 0 else ("#60A5FA" if col_idx == 6 else Colors.TEXT)
                d_prefix = "📌 " if is_today else ""
                lbl_d = tk.Label(cell_f, text=f"{d_prefix}{day_num}", font=Fonts.CAPTION_BOLD if is_today else Fonts.TINY, fg=d_color, bg=cell_bg, anchor="w", padx=4, pady=2)
                lbl_d.pack(fill="x")

                # 일정 배지 렌더링 (최대 3개)
                day_evs = events_by_date.get(curr_date_str, [])
                for ev in day_evs[:3]:
                    t_str = ev["title"]
                    if len(t_str) > 9:
                        t_str = t_str[:8] + ".."
                    badge = tk.Label(cell_f, text=f"• {t_str}", font=("맑은 고딕", 8), fg=ev["color"], bg=cell_bg, anchor="w", padx=2)
                    badge.pack(fill="x")
                    badge.bind("<Button-1>", lambda e, ds=curr_date_str: self._on_select_cal_date(ds))

                if len(day_evs) > 3:
                    lbl_more = tk.Label(cell_f, text=f"+{len(day_evs)-3}건 더보기", font=("맑은 고딕", 7), fg=Colors.TEXT_MUTED, bg=cell_bg, anchor="w", padx=2)
                    lbl_more.pack(fill="x")
                    lbl_more.bind("<Button-1>", lambda e, ds=curr_date_str: self._on_select_cal_date(ds))

                # 클릭 이벤트 바인딩 (선택 및 상세 표시, 더블클릭 시 일정 추가)
                cell_f.bind("<Button-1>", lambda e, ds=curr_date_str: self._on_select_cal_date(ds))
                lbl_d.bind("<Button-1>", lambda e, ds=curr_date_str: self._on_select_cal_date(ds))
                cell_f.bind("<Double-1>", lambda e, ds=curr_date_str: self._show_add_event_for_selected_date(ds))

        for col in range(7):
            self.frm_cal_grid.grid_columnconfigure(col, weight=1)
        for row in range(len(cal_matrix) + 1):
            self.frm_cal_grid.grid_rowconfigure(row, weight=1)

        self._show_day_detail_events(self.cal_selected_date)

    def _on_select_cal_date(self, date_str: str):
        self.cal_selected_date = date_str
        self._show_day_detail_events(date_str)
        self._render_month_calendar()

    def _show_day_detail_events(self, date_str: str):
        if not hasattr(self, "tree_day_events") or not self.tree_day_events.winfo_exists():
            return
        for item in self.tree_day_events.get_children():
            self.tree_day_events.delete(item)

        if hasattr(self, "lbl_cal_detail_date") and self.lbl_cal_detail_date.winfo_exists():
            self.lbl_cal_detail_date.configure(text=f"📅 {date_str} 일정 상세")

        # 나이스 학사일정
        for idx, ev in enumerate(getattr(self, "cached_schedule", [])):
            if ev.get("date") == date_str:
                try:
                    self.tree_day_events.insert("", "end", iid=f"neis_det_{idx}_{ev.get('id', '')}", values=("🏫 나이스 학사", ev.get("event", ev.get("title", ""))))
                except Exception:
                    pass

        # 로컬 사용자 일정
        for idx, ev in enumerate(calendar_manager.load_local_events()):
            if ev.get("date") == date_str:
                try:
                    self.tree_day_events.insert("", "end", iid=f"user_det_{idx}_{ev.get('id', '')}", values=("📝 사용자 일정", ev.get("title", "")))
                except Exception:
                    pass

    def _show_add_event_for_selected_date(self, target_date: Optional[str] = None):
        d_val = target_date or getattr(self, "cal_selected_date", datetime.now().strftime("%Y-%m-%d"))
        dlg = tk.Toplevel(self)
        dlg.title(f"[{d_val}] 새 교직 일정 등록")
        dlg.geometry("420x280")
        dlg.configure(bg=Colors.BG)
        dlg.attributes("-topmost", True)

        c = tk.Frame(dlg, bg=Colors.BG, padx=20, pady=16)
        c.pack(fill="both", expand=True)

        tk.Label(c, text=f"📅 {d_val} 새 일정 등록", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.BG).pack(anchor="w", pady=(0, 10))

        tk.Label(c, text="일정 제목:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.BG).pack(anchor="w")
        ent_title = tk.Entry(c, font=Fonts.BODY, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY)
        ent_title.pack(fill="x", pady=(2, 8), ipady=3)
        ent_title.focus_set()

        tk.Label(c, text="시간 (선택, 예: 14:00 또는 종일):", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.BG).pack(anchor="w")
        ent_time = tk.Entry(c, font=Fonts.BODY, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY)
        ent_time.insert(0, "종일")
        ent_time.pack(fill="x", pady=(2, 12), ipady=3)

        btn_row = tk.Frame(c, bg=Colors.BG)
        btn_row.pack(fill="x", pady=(6, 0))

        def _save():
            title = ent_title.get().strip()
            if not title:
                messagebox.showinfo("안내", "일정 제목을 입력하세요.", parent=dlg)
                return
            t_str = ent_time.get().strip() or "종일"
            calendar_manager.add_event(d_val, t_str, title)
            dlg.destroy()
            self._render_month_calendar()
            ToastNotification.show(self, f"'{title}' 일정이 등록되었습니다!")

        PrimaryButton(btn_row, text="💾 등록 완료", command=_save).pack(side="right")
        GhostButton(btn_row, text="취소", command=dlg.destroy).pack(side="left")

    def _delete_selected_day_event(self):
        sel = self.tree_day_events.selection()
        if not sel:
            messagebox.showinfo("안내", "삭제할 사용자 일정을 선택하세요.", parent=self)
            return
        iid = sel[0]
        if iid.startswith("neis_"):
            messagebox.showwarning("삭제 불가", "나이스 학사일정은 교육청 나이스 공식 일정이므로 삭제할 수 없습니다.", parent=self)
            return
        calendar_manager.delete_event(iid)
        self._render_month_calendar()
        ToastNotification.show(self, "일정이 삭제되었습니다.")

    def _open_obsidian_graph_dialog(self):
        """옵시디언 지식 네트워크 그래프 뷰 창 열기"""
        top = tk.Toplevel(self)
        top.title("🔮 모두의 메모 - 옵시디언 지식 네트워크 그래프 뷰")
        top.geometry("980x680")
        top.minsize(820, 560)
        top.configure(bg="#060A14")
        top.attributes("-topmost", True)
        graph = ObsidianGraphCanvas(top)
        graph.pack(fill="both", expand=True)

    # =========================================================================
    # 페이지: 종합적 시간표 관리 및 최적 수업 교체 대안 로직 시스템
    # =========================================================================
    def _build_page_timetable_system(self, parent: tk.Frame):
        ts = get_timetable_system()

        top_bar = tk.Frame(parent, bg=Colors.CARD_BG, padx=16, pady=10)
        top_bar.pack(fill="x", pady=(0, 10))

        tk.Label(top_bar, text="🕒 시간표 관리 & 수업 교체 대안 추천 시스템", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(side="left")

        # 우측 제어 바
        right_bar = tk.Frame(top_bar, bg=Colors.CARD_BG)
        right_bar.pack(side="right")

        tk.Label(right_bar, text="기준 교사:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left", padx=(0, 4))
        all_teachers = ts.get_all_teacher_names()
        default_teacher = all_teachers[0] if all_teachers else "교사"
        self.var_tt_teacher = tk.StringVar(value=default_teacher)
        cbo_teacher = ttk.Combobox(right_bar, textvariable=self.var_tt_teacher, values=ts.get_teacher_display_list(), width=18, state="readonly")
        cbo_teacher.pack(side="left", padx=4)
        cbo_teacher.bind("<<ComboboxSelected>>", lambda e: self._render_timetable_grid())

        SecondaryButton(right_bar, text="📂 시간표 엑셀 변경", command=self._import_timetable_excel).pack(side="left", padx=4)
        PrimaryButton(right_bar, text="🤝 협의회 공강 레이더", command=lambda: MeetingTimeFinderDialog(self)).pack(side="left", padx=4)

        # 메인 좌우 분할
        panes = tk.PanedWindow(parent, orient="horizontal", bg=Colors.BG, sashrelief="flat", bd=0)
        panes.pack(fill="both", expand=True)

        # 좌측: 주간 시간표 테이블
        card_table = CardFrame(panes, padx=14, pady=14)
        panes.add(card_table, minsize=520)
        c_tbl = card_table.get_container()

        tk.Label(c_tbl, text="📅 주간 시간표 테이블 (월~금 1~7교시)", font=Fonts.BODY_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_tbl, text="내 수업 일정을 확인하고, 출장이나 결강 시 우측 추천 시스템을 통해 최적의 교체 대안을 찾으세요.", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(2, 8))

        self.frm_timetable_grid = tk.Frame(c_tbl, bg=Colors.CARD_BG)
        self.frm_timetable_grid.pack(fill="both", expand=True)

        # 우측: 출장 결강 수업 교체 추천 시스템
        card_swap = CardFrame(panes, padx=14, pady=14)
        panes.add(card_swap, minsize=480)
        c_swp = card_swap.get_container()

        tk.Label(c_swp, text="💡 출장·결강 시 최적 수업 교체 대안 로직", font=Fonts.BODY_BOLD, fg=Colors.ACCENT_GLOW, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_swp, text="출장 요일과 빠지는 수업을 선택하면 학급 동료 교사 시간표를 분석하여 최적의 맞교환 대안을 제시합니다.", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(2, 8))

        # 출장 요일 및 교시 선택 바
        sel_box = tk.Frame(c_swp, bg="#08172E", padx=10, pady=8, highlightbackground=Colors.BORDER_CYAN, highlightthickness=1)
        sel_box.pack(fill="x", pady=(0, 8))

        row1 = tk.Frame(sel_box, bg="#08172E")
        row1.pack(fill="x", pady=2)
        tk.Label(row1, text="출장(결강) 요일:", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg="#08172E").pack(side="left")
        self.var_absent_day = tk.StringVar(value="월")
        for d in ["월", "화", "수", "목", "금"]:
            tk.Radiobutton(row1, text=f"{d}요일", variable=self.var_absent_day, value=d, font=Fonts.TINY, fg=Colors.TEXT, bg="#08172E", selectcolor="#050811", activebackground="#08172E", command=self._on_absent_day_changed).pack(side="left", padx=4)

        row2 = tk.Frame(sel_box, bg="#08172E")
        row2.pack(fill="x", pady=4)
        tk.Label(row2, text="빠지는 교시:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#08172E").pack(side="left")
        self.vars_absent_periods = {}
        self.chk_period_frame = tk.Frame(row2, bg="#08172E")
        self.chk_period_frame.pack(side="left", padx=4)

        PrimaryButton(sel_box, text="⚡ 최적 교체 대안 로직 분석 실행", command=self._run_swap_analysis).pack(fill="x", pady=(6, 2))

        # 추천 결과 표시 영역 (스크롤)
        tk.Label(c_swp, text="📊 분석된 최적 교체 대안 및 보강 후보:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(8, 2))
        
        self.txt_swap_results = tk.Text(c_swp, height=14, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", relief="solid", bd=1, padx=8, pady=8, wrap="word")
        self.txt_swap_results.pack(fill="both", expand=True, pady=(0, 6))

        btn_act_row = tk.Frame(c_swp, bg=Colors.CARD_BG)
        btn_act_row.pack(fill="x")
        PrimaryButton(btn_act_row, text="📋 교체 협의 쪽지(메신저) 문구 복사", command=self._copy_swap_message).pack(side="left", fill="x", expand=True, padx=(0, 4))
        GhostButton(btn_act_row, text="초기화", command=lambda: self.txt_swap_results.delete("1.0", "end")).pack(side="right")

        self._on_absent_day_changed()
        self._render_timetable_grid()

    def _on_absent_day_changed(self):
        """출장 요일 변경 시 해당 요일의 수업 교시 체크박스 갱신"""
        for w in self.chk_period_frame.winfo_children():
            w.destroy()
        self.vars_absent_periods.clear()

        ts = get_timetable_system()
        t_name = self.var_tt_teacher.get().split("(")[0].strip()
        day_name = self.var_absent_day.get()
        weekly = ts.get_teacher_weekly(t_name)
        day_lessons = weekly.get(day_name, [])

        for p in range(1, 8):
            lesson = next((x for x in day_lessons if x["period"] == p), None)
            sub = lesson["subject"] if lesson else "공강"
            is_class = sub and sub != "공강"
            var = tk.BooleanVar(value=is_class)
            self.vars_absent_periods[p] = var
            chk = tk.Checkbutton(
                self.chk_period_frame,
                text=f"{p}교시",
                variable=var,
                font=Fonts.TINY,
                fg=Colors.PRIMARY if is_class else Colors.TEXT_MUTED,
                bg="#08172E",
                selectcolor="#050811",
                activebackground="#08172E"
            )
            chk.pack(side="left", padx=2)

    def _render_timetable_grid(self):
        """좌측 주간 시간표 테이블 렌더링"""
        for w in self.frm_timetable_grid.winfo_children():
            w.destroy()

        ts = get_timetable_system()
        t_name = self.var_tt_teacher.get().split("(")[0].strip()
        weekly = ts.get_teacher_weekly(t_name)

        # 요일 헤더
        days = ["월", "화", "수", "목", "금"]
        tk.Label(self.frm_timetable_grid, text="교시 / 시간", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg="#0C2340", relief="solid", bd=1, padx=6, pady=4).grid(row=0, column=0, sticky="nsew", padx=1, pady=1)

        for c_idx, d in enumerate(days, start=1):
            tk.Label(self.frm_timetable_grid, text=f"{d}요일", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT_WHITE, bg="#0C2340", relief="solid", bd=1, padx=8, pady=4).grid(row=0, column=c_idx, sticky="nsew", padx=1, pady=1)

        for p in range(1, 8):
            t_str = PERIOD_TIMES.get(p, "")
            tk.Label(self.frm_timetable_grid, text=f"{p}교시\n{t_str}", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CHIP_BG, relief="solid", bd=1, padx=4, pady=4).grid(row=p, column=0, sticky="nsew", padx=1, pady=1)

            for c_idx, d in enumerate(days, start=1):
                day_lessons = weekly.get(d, [])
                lesson = next((x for x in day_lessons if x["period"] == p), None)
                sub = lesson["subject"] if lesson else "공강"
                cls_name = lesson.get("class", "") if lesson else ""

                if sub and sub != "공강":
                    cell_bg = "#081F38"
                    cell_fg = "#60A5FA"
                    cell_text = f"{sub}\n({cls_name})" if cls_name else f"{sub}"
                else:
                    cell_bg = "#070D1A"
                    cell_fg = "#64748B"
                    cell_text = "공강"

                lbl = tk.Label(self.frm_timetable_grid, text=cell_text, font=Fonts.CAPTION_BOLD if sub != "공강" else Fonts.TINY, fg=cell_fg, bg=cell_bg, relief="solid", bd=1, padx=4, pady=4)
                lbl.grid(row=p, column=c_idx, sticky="nsew", padx=1, pady=1)

        for col in range(6):
            self.frm_timetable_grid.grid_columnconfigure(col, weight=1)
        for row in range(8):
            self.frm_timetable_grid.grid_rowconfigure(row, weight=1)

        self._on_absent_day_changed()

    def _run_swap_analysis(self):
        """출장 결강 시 최적 수업 교체 로직 분석 실행"""
        ts = get_timetable_system()
        t_name = self.var_tt_teacher.get().split("(")[0].strip()
        day_name = self.var_absent_day.get()

        selected_periods = [p for p, v in self.vars_absent_periods.items() if v.get()]
        if not selected_periods:
            messagebox.showinfo("안내", "빠지는 수업 교시를 최소 1개 이상 선택해 주세요.", parent=self)
            return

        suggestions = ts.suggest_swap_alternatives(t_name, day_name, selected_periods)

        self.txt_swap_results.delete("1.0", "end")
        self.txt_swap_results.insert("end", f"📌 [{t_name} 선생님] {day_name}요일 출장 수업 교체 최적 대안 분석 결과\n", "title")
        self.txt_swap_results.insert("end", "=" * 55 + "\n\n")

        for s in suggestions:
            p = s["period"]
            sub = s["subject"]
            cls_n = s["class"]
            time_n = s["time"]

            self.txt_swap_results.insert("end", f"▶ {p}교시 ({time_n}) : {cls_n} {sub}\n", "header")

            # 1순위: 당일 맞교환
            self.txt_swap_results.insert("end", "  🥇 [1순위: 당일 교시 맞교환] (학생 시간표 변경 최소화)\n")
            if s["same_day_swaps"]:
                for sw in s["same_day_swaps"]:
                    self.txt_swap_results.insert("end", f"     • {sw['desc']}\n")
            else:
                self.txt_swap_results.insert("end", "     - 당일 맞교환 가능한 학급 교과 교사가 없습니다.\n")

            # 2순위: 요일 간 맞교환
            self.txt_swap_results.insert("end", "  🥈 [2순위: 요일 간 상호 맞교환] (상호 공강 충돌 없음)\n")
            if s["cross_day_swaps"]:
                for sw in s["cross_day_swaps"][:4]:
                    self.txt_swap_results.insert("end", f"     • {sw['desc']}\n")
            else:
                self.txt_swap_results.insert("end", "     - 조건에 부합하는 요일 간 맞교환 슬롯이 없습니다.\n")

            # 3순위: 보강 가능 후보
            self.txt_swap_results.insert("end", "  🥉 [3순위: 보강(대강) 가능 교사 후보]\n")
            if s["substitute_candidates"]:
                cand_str = ", ".join(s["substitute_candidates"][:6])
                self.txt_swap_results.insert("end", f"     • 해당 교시 공강 교사: {cand_str} 등\n")
            else:
                self.txt_swap_results.insert("end", "     - 해당 교시 공강 교사가 없습니다.\n")

            self.txt_swap_results.insert("end", "\n" + "-" * 50 + "\n\n")

        self.last_swap_suggestions = suggestions

    def _copy_swap_message(self):
        """동료 교사에게 보낼 나이스 메신저 협의 쪽지 자동 생성 및 복사"""
        text = self.txt_swap_results.get("1.0", "end").strip()
        if not text:
            messagebox.showinfo("안내", "먼저 [최적 교체 대안 로직 분석 실행]을 진행해 주세요.", parent=self)
            return

        t_name = self.var_tt_teacher.get().split("(")[0].strip()
        day_name = self.var_absent_day.get()

        msg = f"[수업 교체 협의 요청]\n안녕하세요 선생님! {t_name}입니다.\n제가 {day_name}요일 출장(공무)으로 인해 수업 교체를 협의드리고자 합니다.\n\n"
        msg += text[:600]
        msg += "\n\n시간 괜찮으실 때 확인 부탁드립니다. 감사합니다!"

        self.clipboard_clear()
        self.clipboard_append(msg)
        ToastNotification.show(self, "교체 협의 쪽지 문구가 클립보드에 복사되었습니다! (Ctrl+V로 메신저에 붙여넣기)")

    def _import_timetable_excel(self):
        f = filedialog.askopenfilename(
            title="나이스 전교사 시간표 엑셀 파일 선택",
            filetypes=[("Excel 파일", "*.xlsx;*.xls"), ("CSV 파일", "*.csv"), ("모든 파일", "*.*")]
        )
        if f:
            ts = get_timetable_system()
            ok = ts.load_timetable_file(f)
            if ok:
                ToastNotification.show(self, "시간표 데이터가 성공적으로 갱신되었습니다!")
                self._render_timetable_grid()
            else:
                messagebox.showerror("오류", "시간표 파일을 읽는 데 실패했습니다. 나이스 전교사 주간 시간표 양식인지 확인해 주세요.")

    # =========================================================================
    # 페이지 10: 학교 밖 원격지원 EVPN
    # =========================================================================
    def _build_page_evpn(self, parent: tk.Frame):
        card = CardFrame(parent, padx=20, pady=20)
        card.pack(fill="both", expand=True)
        c = card.get_container()

        tk.Label(c, text="학교 밖 원격업무지원(EVPN) 자동 연결", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c, text="재택근무나 학교 밖에서 AXGATE VPN을 통해 교육행정망에 원클릭으로 안전하게 접속합니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 14))

        ctrl_row = tk.Frame(c, bg=Colors.CARD_BG)
        ctrl_row.pack(fill="x", pady=(0, 10))
        PrimaryButton(ctrl_row, text="🚀 원클릭 EVPN 연결", command=lambda: self._execute_evpn("connect")).pack(side="left", padx=(0, 4))
        SecondaryButton(ctrl_row, text="연결 해제 (끊기)", command=lambda: self._execute_evpn("disconnect")).pack(side="left", padx=2)
        SecondaryButton(ctrl_row, text="EVPN 상태 점검", command=lambda: self._execute_evpn("status")).pack(side="left", padx=2)
        SecondaryButton(ctrl_row, text="업무포털 핑(Ping) 테스트", command=lambda: self._execute_evpn("ping")).pack(side="left", padx=2)
        GhostButton(ctrl_row, text="🛠️ EVPN 도우미 설치 (최초 1회)", command=lambda: self._execute_evpn("install")).pack(side="right", padx=2)

        # EVPN 계정 빠른 설정 바
        acc_bar = tk.Frame(c, bg="#0A182E", padx=10, pady=6, highlightbackground=Colors.BORDER_CYAN, highlightthickness=1)
        acc_bar.pack(fill="x", pady=(0, 8))

        tk.Label(acc_bar, text="🔑 EVPN 아이디:", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg="#0A182E").pack(side="left")
        self.entry_evpn_user = tk.Entry(acc_bar, width=14, font=Fonts.CAPTION)
        self.entry_evpn_user.insert(0, self.cfg.get("evpn_user", ""))
        self.entry_evpn_user.pack(side="left", padx=(4, 8), ipady=2)

        def _save_evpn_user():
            u = self.entry_evpn_user.get().strip()
            self.cfg["evpn_user"] = u
            config_manager.save_config({"evpn_user": u})
            ToastNotification.show(self, f"EVPN 아이디가 저장되었습니다: {u}")
            self._execute_evpn(f"setup --user {u}")

        GhostButton(acc_bar, text="아이디 저장", command=_save_evpn_user).pack(side="left", padx=2)

        tk.Label(acc_bar, text="※ 비밀번호는 인증서 암호와 동일하거나 [비밀번호 등록]으로 안전 금고에 보관됩니다.", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#0A182E").pack(side="left", padx=(10, 0))

        tk.Label(c, text="EVPN 연결 콘솔 출력 로그", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(8, 2))
        self.txt_evpn_log = tk.Text(c, height=16, font=Fonts.CODE, bg=Colors.NAVY, fg="#4ade80", relief="flat", padx=12, pady=12, wrap="word")
        self.txt_evpn_log.pack(fill="both", expand=True)
        self.txt_evpn_log.insert("end", "[EVPN 안내] 학교 밖에서 나이스/에듀파인이 열리지 않을 때 [원클릭 EVPN 연결]을 누르세요.\n연결 후 모든 나이스/에듀파인 기능이 동일하게 작동합니다.\n처음 실행 시 [🛠️ EVPN 도우미 설치]를 먼저 1회 진행하세요.\n")

    def _execute_evpn(self, action: str):
        self.txt_evpn_log.delete("1.0", "end")
        self.txt_evpn_log.insert("end", f"[EVPN] {action.upper()} 실행 중...\n")

        needs_helper_install = [False]

        def _on_status(msg):
            def _u():
                self.txt_evpn_log.insert("end", f"  {msg}\n")
                self.txt_evpn_log.see("end")
                if "도우미가 아직 설치되지 않았습니다" in msg:
                    needs_helper_install[0] = True
            self.after(0, _u)

        def _on_finish(ok, msg):
            def _d():
                if ok:
                    ToastNotification.show(self, f"EVPN 작업 완료: {msg}")
                else:
                    if needs_helper_install[0]:
                        ans = messagebox.askyesno(
                            "EVPN 도우미 설치 필요",
                            "원클릭 자동 로그인을 위해 EVPN 도우미(예약 작업) 설치가 필요합니다.\n\n"
                            "지금 설치하시겠습니까?\n"
                            "(화면에 '이 앱이 디바이스를 변경하도록 허용하시겠어요?' 가 뜨면 [예]를 눌러주세요)"
                        )
                        if ans:
                            self._execute_evpn("install")
                            return
                    messagebox.showerror("EVPN 오류", msg)
            self.after(0, _d)

        automation_launcher.launch_evpn(action, on_status=_on_status, on_finish=_on_finish)

    # =========================================================================
    # 페이지 11: 환경설정 & API
    # =========================================================================
    def _build_page_settings(self, parent: tk.Frame):
        card = CardFrame(parent, padx=24, pady=24)
        card.pack(fill="both", expand=True)
        c = card.get_container()

        tk.Label(c, text="프로그램 환경설정 및 API 연동", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 20))

        tk.Label(c, text="학교명:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=1, column=0, sticky="w", pady=6)
        self.entry_school_name = tk.Entry(c, width=32, font=Fonts.CAPTION)
        self.entry_school_name.insert(0, self.cfg.get("school_name", "창원용호고등학교"))
        self.entry_school_name.grid(row=1, column=1, sticky="w", pady=6, ipady=3)
        SecondaryButton(c, text="학교 검색", command=self._search_school_dialog).grid(row=1, column=2, sticky="w", padx=6)

        tk.Label(c, text="교육청 코드:", font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=2, column=0, sticky="w", pady=6)
        self.entry_office_code = tk.Entry(c, width=15, font=Fonts.CAPTION)
        self.entry_office_code.insert(0, self.cfg.get("office_code", "S10"))
        self.entry_office_code.grid(row=2, column=1, sticky="w", pady=6, ipady=3)

        tk.Label(c, text="학교 코드:", font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=3, column=0, sticky="w", pady=6)
        self.entry_school_code = tk.Entry(c, width=15, font=Fonts.CAPTION)
        self.entry_school_code.insert(0, self.cfg.get("school_code", "9010185"))
        self.entry_school_code.grid(row=3, column=1, sticky="w", pady=6, ipady=3)

        tk.Label(c, text="담당 학년 / 반:", font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=4, column=0, sticky="w", pady=6)
        gb_frame = tk.Frame(c, bg=Colors.CARD_BG)
        gb_frame.grid(row=4, column=1, sticky="w", pady=6)
        self.entry_grade = tk.Entry(gb_frame, width=5, font=Fonts.CAPTION)
        self.entry_grade.insert(0, self.cfg.get("grade", "1"))
        self.entry_grade.pack(side="left")
        tk.Label(gb_frame, text="학년", fg=Colors.TEXT, bg=Colors.CARD_BG, font=Fonts.CAPTION).pack(side="left", padx=4)
        self.entry_class = tk.Entry(gb_frame, width=5, font=Fonts.CAPTION)
        self.entry_class.insert(0, self.cfg.get("class_num", "1"))
        self.entry_class.pack(side="left", padx=(8, 0))
        tk.Label(gb_frame, text="반", fg=Colors.TEXT, bg=Colors.CARD_BG, font=Fonts.CAPTION).pack(side="left", padx=4)

        tk.Label(c, text="담당 과목(과특):", font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=5, column=0, sticky="w", pady=6)
        self.entry_subject = tk.Entry(c, width=22, font=Fonts.CAPTION)
        self.entry_subject.insert(0, self.cfg.get("subject", "공통국어"))
        self.entry_subject.grid(row=5, column=1, sticky="w", pady=6, ipady=3)

        tk.Label(c, text="비상 연락처(복무용):", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).grid(row=6, column=0, sticky="w", pady=6)
        self.entry_cfg_contact = tk.Entry(c, width=22, font=Fonts.CAPTION)
        self.entry_cfg_contact.insert(0, self.cfg.get("contact", "010-1234-5678"))
        self.entry_cfg_contact.grid(row=6, column=1, sticky="w", pady=6, ipady=3)

        tk.Label(c, text="복무 결재선 프리셋:", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).grid(row=7, column=0, sticky="w", pady=6)
        self.entry_cfg_apprline = tk.Entry(c, width=22, font=Fonts.CAPTION)
        self.entry_cfg_apprline.insert(0, self.cfg.get("approval_line", "기본결재선"))
        self.entry_cfg_apprline.grid(row=7, column=1, sticky="w", pady=6, ipady=3)

        tk.Label(c, text="기본 수신 Gmail:", font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=8, column=0, sticky="w", pady=6)
        self.entry_cfg_gmail = tk.Entry(c, width=32, font=Fonts.CAPTION)
        self.entry_cfg_gmail.insert(0, self.cfg.get("gmail_recipient", ""))
        self.entry_cfg_gmail.grid(row=8, column=1, sticky="w", pady=6, ipady=3)

        tk.Label(c, text="Gemini API Key:", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).grid(row=9, column=0, sticky="w", pady=(14, 6))
        self.entry_gemini_key = tk.Entry(c, width=42, show="*", font=Fonts.CAPTION)
        self.entry_gemini_key.insert(0, self.cfg.get("gemini_api_key", ""))
        self.entry_gemini_key.grid(row=9, column=1, sticky="w", pady=(14, 6), ipady=3)

        tk.Label(c, text="Gemini 모델 선택:", font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=10, column=0, sticky="w", pady=6)
        self.combo_gemini_model = ttk.Combobox(c, values=["gemini-2.5-flash-lite", "gemini-2.0-flash", "gemini-1.5-flash"], width=26, state="readonly")
        self.combo_gemini_model.set(self.cfg.get("gemini_model", "gemini-2.5-flash-lite"))
        self.combo_gemini_model.grid(row=10, column=1, sticky="w", pady=6)

        PrimaryButton(c, text="설정 저장 및 적용", command=self._save_settings).grid(row=11, column=1, sticky="w", pady=(16, 20))

        # 로컬 인증서 & 암호 관리 (문서함 탭에서 이동됨)
        tk.Label(c, text="🔒 교육행정 전자서명 인증서 & 암호 관리 (Windows 자격증명)", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).grid(row=12, column=0, columnspan=3, sticky="w", pady=(10, 4))
        tk.Label(c, text="비밀번호는 화면과 로그에 평문 노출되지 않으며 Windows 안전 자격증명에 암호화 보관됩니다.", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).grid(row=13, column=0, columnspan=3, sticky="w", pady=(0, 8))

        tk.Label(c, text="교육행정 인증서:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=14, column=0, sticky="w", pady=4)
        self.combo_certs = ttk.Combobox(c, width=32, state="readonly")
        self.combo_certs.grid(row=14, column=1, sticky="w", pady=4)

        tk.Label(c, text="인증서 비밀번호:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=15, column=0, sticky="w", pady=4)
        pw_box = tk.Frame(c, bg=Colors.CARD_BG)
        pw_box.grid(row=15, column=1, sticky="w", pady=4)

        self.entry_cert_pw = tk.Entry(pw_box, show="*", width=22, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        self.entry_cert_pw.pack(side="left", ipady=3)
        self.btn_show_pw = SecondaryButton(pw_box, text="표시", command=self._toggle_pw_visibility)
        self.btn_show_pw.pack(side="left", padx=4)

        PrimaryButton(c, text="로컬 자격증명에 암호 안전하게 저장", command=self._save_cert_credential).grid(row=16, column=1, sticky="w", pady=(6, 8))

        self.lbl_cred_status_box = tk.Label(c, text="상태 확인 중...", font=Fonts.CAPTION, bg=Colors.CHIP_BG, fg=Colors.TEXT, padx=12, pady=8, justify="left", anchor="w")
        self.lbl_cred_status_box.grid(row=17, column=0, columnspan=3, sticky="we", pady=(4, 10))

    # ==========================================
    # 글로벌 단축키 바인딩
    # ==========================================
    def _bind_global_shortcuts(self):
        self.bind("<Control-Return>", lambda e: self._on_shortcut_generate())
        self.bind("<Control-Shift-C>", lambda e: self._on_shortcut_copy())
        self.bind("<Alt-p>", lambda e: self._toggle_privacy_mode())
        self.bind("<Alt-P>", lambda e: self._toggle_privacy_mode())
        self.bind("<Control-m>", lambda e: self._toggle_minibar_mode())
        self.bind("<Control-M>", lambda e: self._toggle_minibar_mode())
        self.bind("<Control-b>", lambda e: self.show_page("bokbut"))
        self.bind("<Control-B>", lambda e: self.show_page("bokbut"))
        self.bind("<Control-Key-1>", lambda e: self.show_page("briefing"))
        self.bind("<Control-Key-2>", lambda e: self.show_page("document_ai"))
        self.bind("<Control-Key-3>", lambda e: self.show_page("doc_summary"))
        self.bind("<Control-Key-4>", lambda e: self.show_page("approval"))
        self.bind("<Control-Key-5>", lambda e: self.show_page("bokmu_chulgyeol"))
        self.bind("<Control-Key-6>", lambda e: self.show_page("punui_budget"))
        self.bind("<Control-Key-7>", lambda e: self.show_page("student_ai"))
        self.bind("<Control-Key-8>", lambda e: self.show_page("memo_mail"))
        self.bind("<Control-Key-9>", lambda e: self.show_page("calendar"))
        self.bind("<Control-Key-0>", lambda e: self.show_page("evpn_tool"))

    def _toggle_minibar_mode(self):
        """축소 시 상단 메뉴바만 보이도록 화면 전환 (토글)"""
        if not self.is_minibar_mode:
            self.saved_full_geometry = self.geometry()
            self.is_minibar_mode = True
            self.body_container.pack_forget()
            self.minsize(580, 56)
            w = max(self.winfo_width(), 780)
            x = self.winfo_x()
            y = self.winfo_y()
            self.geometry(f"{w}x56+{x}+{y}")
            self.btn_minibar.configure(text="⤢ 대시보드 복원 (Ctrl+M)")
            ToastNotification.show(self, "메뉴바 전용 모드로 축소되었습니다. (Ctrl+M으로 복원)")
        else:
            self.is_minibar_mode = False
            self.minsize(Spacing.MIN_WINDOW_WIDTH, Spacing.MIN_WINDOW_HEIGHT)
            self.body_container.pack(side="top", fill="both", expand=True)
            if self.saved_full_geometry:
                self.geometry(self.saved_full_geometry)
            else:
                self.geometry("1260x860")
            self.btn_minibar.configure(text="➖ 메뉴바 축소 (Ctrl+M)")
            ToastNotification.show(self, "전체 대시보드로 복원되었습니다.")

    def _on_shortcut_generate(self):
        if self.current_page_id == "document_ai":
            self._generate_official_document()
        elif self.current_page_id == "student_ai":
            self._generate_gemini_record()
        elif self.current_page_id == "doc_summary":
            self._run_doc_summary()

    def _on_shortcut_copy(self):
        if self.current_page_id == "document_ai":
            self._copy_document_to_clipboard()
        elif self.current_page_id == "student_ai":
            self._copy_record_to_clipboard()

    def _toggle_privacy_mode(self):
        self.privacy_mode = not self.privacy_mode
        self.cfg["privacy_mode"] = self.privacy_mode
        config_manager.save_config({"privacy_mode": self.privacy_mode})
        self.btn_privacy.configure(text=f"화면 가리기: {'ON' if self.privacy_mode else 'OFF'}")
        self._refresh_students_tree()
        self._refresh_credential_ui()
        ToastNotification.show(self, f"프라이버시 모드가 {'활성화' if self.privacy_mode else '해제'}되었습니다.")

    def _toggle_topmost(self):
        cur = not self.attributes("-topmost")
        self.attributes("-topmost", cur)
        self.btn_topmost.configure(text="📌 항상 위: ON" if cur else "📌 항상 위: OFF")
        self.cfg["always_on_top"] = cur
        config_manager.save_config({"always_on_top": cur})

    # ==========================================
    # 초기 데이터 로드 및 갱신 비동기 루틴
    # ==========================================
    def _load_initial_data(self):
        self._refresh_credential_ui()
        threading.Thread(target=self._fetch_neis_data_thread, daemon=True).start()
        
        # 브리핑 페이지 빠른 메모 로드
        m_data = memo_manager.load_memo_data()
        q_memo = m_data.get("quick_memo", "")
        if hasattr(self, "txt_brief_memo") and self.txt_brief_memo.winfo_exists():
            self.txt_brief_memo.delete("1.0", "end")
            self.txt_brief_memo.insert("1.0", q_memo)
        if hasattr(self, "txt_quick_memo") and self.txt_quick_memo.winfo_exists():
            self.txt_quick_memo.delete("1.0", "end")
            self.txt_quick_memo.insert("1.0", q_memo)

        # 이미 위젯이 로드된 경우에만 안전하게 갱신
        if hasattr(self, "tree_students") and self.tree_students.winfo_exists():
            self._refresh_students_tree()
        if hasattr(self, "tree_todo") and self.tree_todo.winfo_exists():
            self._refresh_todo_tree()
        if hasattr(self, "tree_approval") and self.tree_approval.winfo_exists():
            self._refresh_approval_lines()
        if hasattr(self, "tree_calendar") and self.tree_calendar.winfo_exists():
            self._refresh_combined_calendar()
        if hasattr(self, "tree_budget") and self.tree_budget.winfo_exists():
            self._refresh_budget_ui()
        self._update_kpi_counts()

    def _update_kpi_counts(self):
        try:
            m_data = memo_manager.load_memo_data()
            todos = m_data.get("todos", [])
            pending_todos = sum(1 for t in todos if not t.get("done"))
            if "todos" in getattr(self, "kpi_cards", {}):
                self.kpi_cards["todos"].update_count(pending_todos)
        except Exception:
            pass

    def _refresh_combined_calendar(self):
        if not hasattr(self, "tree_calendar") or not self.tree_calendar.winfo_exists():
            return

        for item in self.tree_calendar.get_children():
            self.tree_calendar.delete(item)

        # 백그라운드에서 구글 일정 및 NEIS 결합 로드하여 UI 멈춤 방지
        def _worker():
            try:
                google_events = google_integration.get_upcoming_events(max_results=10)
            except Exception:
                google_events = []
            combined = calendar_manager.get_combined_schedule(google_events, getattr(self, "cached_schedule", []))

            def _populate():
                if not hasattr(self, "tree_calendar") or not self.tree_calendar.winfo_exists():
                    return
                for item in self.tree_calendar.get_children():
                    self.tree_calendar.delete(item)
                for i, ev in enumerate(combined):
                    try:
                        # 고유 iid로 중복 삽입 에러(TclError) 원천 차단
                        unique_id = f"evt_{i}_{ev.get('id', '')}"
                        self.tree_calendar.insert(
                            "",
                            "end",
                            iid=unique_id,
                            values=(ev.get("date", ""), ev.get("time", ""), ev.get("source", ""), ev.get("title", "")),
                        )
                    except Exception:
                        pass
            try:
                if self.winfo_exists():
                    self.after(0, _populate)
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def _show_add_event_dialog(self):
        dlg = tk.Toplevel(self)
        dlg.title("새 교직 일정 등록")
        dlg.geometry("440x360")
        dlg.configure(bg=Colors.BG)
        dlg.attributes("-topmost", True)

        card = CardFrame(dlg, padx=20, pady=20)
        card.pack(fill="both", expand=True, padx=12, pady=12)
        c = card.get_container()

        tk.Label(c, text="새 교직 일정 등록", font=Fonts.TITLE_CARD, bg=Colors.CARD_BG).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        tk.Label(c, text="날짜 (YYYY-MM-DD):", font=Fonts.CAPTION, bg=Colors.CARD_BG).grid(row=1, column=0, sticky="w", pady=4)
        e_date = tk.Entry(c, width=22, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        e_date.insert(0, datetime.now().strftime("%Y-%m-%d"))
        e_date.grid(row=1, column=1, sticky="w", pady=4, ipady=2)

        tk.Label(c, text="시간:", font=Fonts.CAPTION, bg=Colors.CARD_BG).grid(row=2, column=0, sticky="w", pady=4)
        e_time = tk.Entry(c, width=22, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        e_time.insert(0, "09:00")
        e_time.grid(row=2, column=1, sticky="w", pady=4, ipady=2)

        tk.Label(c, text="구분:", font=Fonts.CAPTION, bg=Colors.CARD_BG).grid(row=3, column=0, sticky="w", pady=4)
        c_cat = ttk.Combobox(c, values=["수업", "교무", "학급", "상담", "출장", "연수", "행사"], width=19, state="readonly")
        c_cat.current(0)
        c_cat.grid(row=3, column=1, sticky="w", pady=4)

        tk.Label(c, text="일정 제목:", font=Fonts.CAPTION_BOLD, bg=Colors.CARD_BG).grid(row=4, column=0, sticky="w", pady=4)
        e_title = tk.Entry(c, width=22, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        e_title.grid(row=4, column=1, sticky="w", pady=4, ipady=2)

        tk.Label(c, text="메모/장소:", font=Fonts.CAPTION, bg=Colors.CARD_BG).grid(row=5, column=0, sticky="w", pady=4)
        e_memo = tk.Entry(c, width=22, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        e_memo.grid(row=5, column=1, sticky="w", pady=4, ipady=2)

        def _save():
            t = e_title.get().strip()
            if not t:
                messagebox.showwarning("입력 필요", "일정 제목을 입력하세요.")
                return
            calendar_manager.add_event(e_date.get(), e_time.get(), t, c_cat.get(), e_memo.get())
            dlg.destroy()
            self._refresh_combined_calendar()
            if hasattr(self, "ssampin_view"):
                self.ssampin_view.refresh_all()
            ToastNotification.show(self, "일정이 등록되었습니다.")

        PrimaryButton(c, text="저장 및 등록", command=_save).grid(row=6, column=1, sticky="e", pady=(16, 0))

    def _delete_selected_event(self):
        sel = self.tree_calendar.selection()
        if not sel:
            messagebox.showinfo("안내", "삭제할 일정을 선택하세요.")
            return
        eid = sel[0]
        if eid.startswith("ev_"):
            calendar_manager.delete_event(eid)
            self._refresh_combined_calendar()
            if hasattr(self, "ssampin_view"):
                self.ssampin_view.refresh_all()
            ToastNotification.show(self, "일정이 삭제되었습니다.")
        else:
            messagebox.showinfo("안내", "학사일정 또는 구글 일정은 해당 포털에서 관리됩니다.")

    # ==========================================
    # 공문서 기안 AI 자동화
    # ==========================================
    def _generate_official_document(self):
        api_key = self.cfg.get("gemini_api_key", "").strip()
        if not api_key:
            messagebox.showwarning("API Key 필요", "[환경설정] 탭에서 Gemini API Key를 먼저 입력해 주세요.")
            self.show_page("settings")
            return

        title_hint = self.entry_doc_title.get().strip()
        points = self.txt_doc_points.get("1.0", "end-1c").strip()
        if not title_hint or not points:
            self.lbl_doc_inline_err.configure(text="제목과 핵심 내용은 필수 입력 항목입니다.")
            return

        self.lbl_doc_inline_err.configure(text="")
        doc_type = self.doc_type_chips.get_selected()
        basis = self.entry_doc_basis.get().strip()
        model = self.cfg.get("gemini_model", "gemini-2.5-flash-lite")

        self.btn_gen_doc.configure(state="disabled", text="기안문 작성 중...")
        self.lbl_doc_meta.configure(text="Gemini AI가 대한민국 공문 규격 기안문을 작성하고 있습니다...")
        self.empty_doc_state.pack_forget()

        def _worker():
            ok, text, meta = document_assistant.generate_official_document(
                api_key=api_key,
                title_hint=title_hint,
                content_points=points,
                doc_type=doc_type,
                related_basis=basis,
                model_name=model,
            )

            def _done():
                self.btn_gen_doc.configure(state="normal", text="기안문 생성 (Ctrl+Enter)")
                if ok:
                    self.txt_doc_result.pack(fill="both", expand=True)
                    self.txt_doc_result.delete("1.0", "end")
                    self.txt_doc_result.insert("1.0", text)
                    self.lbl_doc_meta.configure(text=f"작성 완료 | {meta.get('chars', 0)}자 | 규격 검증 통과")
                    ToastNotification.show(self, "공문서 기안문이 성공적으로 완성되었습니다.")
                else:
                    self.empty_doc_state.pack(fill="both", expand=True)
                    messagebox.showerror("생성 오류", text)

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def _copy_document_to_clipboard(self):
        text = self.txt_doc_result.get("1.0", "end-1c").strip()
        if not text:
            messagebox.showinfo("안내", "복사할 기안문 내용이 없습니다.")
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        ToastNotification.show(self, "공문서가 클립보드에 복사되었습니다. 에듀파인에 붙여넣기(Ctrl+V)하세요.")

    # ==========================================
    # 로컬 자격증명 & 자동 로그인
    # ==========================================
    def _refresh_credential_ui(self):
        avail_certs = credential_manager.get_available_certificates()
        if hasattr(self, "combo_certs") and self.combo_certs.winfo_exists():
            self.combo_certs["values"] = avail_certs

        saved = credential_manager.get_saved_credential()
        current_cert = saved.get("cert_name") or (avail_certs[0] if avail_certs else "")
        if hasattr(self, "combo_certs") and self.combo_certs.winfo_exists():
            self.combo_certs.set(current_cert)

        display_cert = mask_name(current_cert) if self.privacy_mode else current_cert

        if saved.get("has_password"):
            pw = credential_manager.get_stored_password(current_cert)
            if pw and hasattr(self, "entry_cert_pw") and self.entry_cert_pw.winfo_exists():
                self.entry_cert_pw.delete(0, "end")
                self.entry_cert_pw.insert(0, pw)

            if hasattr(self, "lbl_cert_badge") and self.lbl_cert_badge.winfo_exists():
                self.lbl_cert_badge.configure(text=f"🟢 인증서 로컬 연결됨\n({display_cert})", fg="#4ade80")
            if hasattr(self, "lbl_edufine_status") and self.lbl_edufine_status.winfo_exists():
                self.lbl_edufine_status.configure(text="에듀파인 ● 연결준비", fg=Colors.SUCCESS)
            if hasattr(self, "lbl_cred_status_box") and self.lbl_cred_status_box.winfo_exists():
                self.lbl_cred_status_box.configure(
                    text=f"인증서: {display_cert}\n상태: Windows 자격 증명에 정상 등록됨 (원클릭 자동 로그인 가능)",
                    bg=Colors.SUCCESS_LIGHT,
                    fg=Colors.SUCCESS,
                )
        else:
            if hasattr(self, "lbl_cert_badge") and self.lbl_cert_badge.winfo_exists():
                self.lbl_cert_badge.configure(text="🟡 인증서 암호 등록 필요", fg=Colors.WARNING)
            if hasattr(self, "lbl_edufine_status") and self.lbl_edufine_status.winfo_exists():
                self.lbl_edufine_status.configure(text="에듀파인 ○ 암호필요", fg=Colors.WARNING)
            if hasattr(self, "lbl_cred_status_box") and self.lbl_cred_status_box.winfo_exists():
                self.lbl_cred_status_box.configure(
                    text=f"인증서: {display_cert if display_cert else '미지정'}\n상태: 비밀번호가 저장되지 않았습니다. 입력 후 저장하세요.",
                    bg=Colors.WARNING_LIGHT,
                    fg=Colors.WARNING,
                )

    def _toggle_pw_visibility(self):
        if self.entry_cert_pw.cget("show") == "*":
            self.entry_cert_pw.configure(show="")
            self.btn_show_pw.configure(text="숨김")
        else:
            self.entry_cert_pw.configure(show="*")
            self.btn_show_pw.configure(text="표시")

    def _save_cert_credential(self):
        cert = self.combo_certs.get().strip()
        pw = self.entry_cert_pw.get().strip()
        neis_url = self.cfg.get("neis_url", "https://gne.neis.go.kr")
        ok, msg = credential_manager.save_credential(cert, pw, neis_url)
        if ok:
            ToastNotification.show(self, "인증서 자격증명이 안전하게 저장되었습니다.")
            self._refresh_credential_ui()
            self._append_login_log(f"인증서 자격증명 등록 성공: {mask_name(cert) if self.privacy_mode else cert}")
        else:
            messagebox.showerror("오류", msg)

    def _trigger_login(self, site: str, action: str):
        saved = credential_manager.get_saved_credential()
        if not saved.get("has_password"):
            messagebox.showwarning("암호 필요", "로컬에 저장된 인증서 비밀번호가 없습니다.\n[문서 · 결재] 메뉴에서 암호를 저장해 주세요.")
            self.show_page("approval")
            return

        if site == "neis":
            site_name = "나이스"
        elif site == "gyodetong":
            site_name = "교데통"
        else:
            site_name = "에듀파인"
        self._append_login_log(f"[{datetime.now().strftime('%H:%M:%S')}] {site_name} 자동 로그인 요청 시작")

        def _on_step(msg):
            self._append_login_log(f"  → {msg}")

        def _on_finish(ok, msg):
            if ok:
                self._append_login_log(f"  ★ 성공: {msg}")
                if site == "neis":
                    self.lbl_neis_status.configure(text="나이스 ● 로그인됨", fg=Colors.SUCCESS)
                elif site == "gyodetong":
                    self.lbl_gyodetong_status.configure(text="교데통 ● 로그인됨", fg=Colors.SUCCESS)
                else:
                    self.lbl_edufine_status.configure(text="에듀파인 ● 로그인됨", fg=Colors.SUCCESS)
                ToastNotification.show(self, f"{site_name} 로그인이 완료되었습니다.")
            else:
                self._append_login_log(f"  ✕ 오류 발생: {msg}")
                messagebox.showerror("로그인 오류", msg)

        if site == "neis":
            automation_launcher.launch_neis_open(_on_step, _on_finish)
        elif site == "gyodetong":
            automation_launcher.launch_gyodetong_open(_on_step, _on_finish)
        elif action == "main":
            automation_launcher.launch_edufine_main(_on_step, _on_finish)
        elif action == "open":
            automation_launcher.launch_edufine_doc(_on_step, _on_finish)
        elif action == "cnrs":
            automation_launcher.launch_edufine_cnrs(_on_step, _on_finish)

    def _append_login_log(self, text: str):
        def _u():
            self.txt_login_log.insert("end", text + "\n")
            self.txt_login_log.see("end")
        self.after(0, _u)

    def _refresh_approval_lines(self):
        if not hasattr(self, "tree_approval") or not self.tree_approval.winfo_exists():
            return
        for item in self.tree_approval.get_children():
            self.tree_approval.delete(item)
        lines = automation_launcher.load_approval_lines()
        for l in lines:
            name = l.get("name", "결재선")
            raw = l.get("lines", "")
            try:
                self.tree_approval.insert("", "end", values=(name, str(raw)))
            except Exception:
                pass

    def _add_appr_step(self):
        name = self.entry_appr_member.get().strip()
        a_type = self.combo_appr_type.get().strip()
        if not name:
            messagebox.showinfo("안내", "결재자 성명을 입력하세요.", parent=self)
            return
        step = len(self.tree_appr_steps.get_children()) + 1
        self.tree_appr_steps.insert("", "end", values=(step, name, a_type))
        self.entry_appr_member.delete(0, "end")

    def _clear_appr_steps(self):
        for item in self.tree_appr_steps.get_children():
            self.tree_appr_steps.delete(item)

    def _save_appr_preset(self):
        p_name = self.entry_appr_preset_name.get().strip()
        if not p_name:
            messagebox.showinfo("안내", "결재선 명칭을 입력하세요.", parent=self)
            return
        items = self.tree_appr_steps.get_children()
        if not items:
            messagebox.showinfo("안내", "최소 1명 이상의 결재자를 추가하세요.", parent=self)
            return

        steps_desc = []
        for it in items:
            vals = self.tree_appr_steps.item(it, "values")
            steps_desc.append(f"{vals[1]}({vals[2]})")

        line_str = " → ".join(steps_desc)
        lines = automation_launcher.load_approval_lines()
        existing = next((x for x in lines if x.get("name") == p_name), None)
        if existing:
            existing["lines"] = line_str
        else:
            lines.append({"name": p_name, "lines": line_str})

        automation_launcher.save_approval_lines(lines)
        self._refresh_approval_lines()
        ToastNotification.show(self, f"'{p_name}' 결재선이 저장되어 에듀파인에 자동 연동되었습니다!")

    def _delete_appr_preset(self):
        sel = self.tree_approval.selection()
        if not sel:
            messagebox.showinfo("안내", "삭제할 결재선을 선택하세요.", parent=self)
            return
        vals = self.tree_approval.item(sel[0], "values")
        p_name = vals[0]
        lines = automation_launcher.load_approval_lines()
        lines = [x for x in lines if x.get("name") != p_name]
        automation_launcher.save_approval_lines(lines)
        self._refresh_approval_lines()
        ToastNotification.show(self, f"'{p_name}' 결재선이 삭제되었습니다.")

    def _apply_appr_preset_to_edufine(self):
        sel = self.tree_approval.selection()
        if not sel:
            messagebox.showinfo("안내", "에듀파인에 적용할 결재선을 선택하세요.", parent=self)
            return
        vals = self.tree_approval.item(sel[0], "values")
        p_name = vals[0]
        self.cfg["approval_line"] = p_name
        config_manager.save_config({"approval_line": p_name})
        ToastNotification.show(self, f"'{p_name}' 결재선이 기본 에듀파인 결재선으로 지정되었습니다!")

    # ==========================================
    # NEIS 급식 & 시간표 비동기 조회
    # ==========================================
    def _fetch_neis_data_thread(self):
        office = self.cfg.get("office_code", "S10")
        code = self.cfg.get("school_code", "9051056")
        sch_type = self.cfg.get("school_type", "중학교")
        grade = self.cfg.get("grade", "1")
        class_num = self.cfg.get("class_num", "7")
        api_key = self.cfg.get("neis_api_key", "")
        today_ymd = datetime.now().strftime("%Y%m%d")

        meal = neis_api.get_meal_info(office, code, today_ymd, api_key)
        now = datetime.now()
        s_this = neis_api.get_monthly_schedule(office, code, now.year, now.month, api_key)
        next_month = 1 if now.month == 12 else now.month + 1
        next_year = now.year + 1 if now.month == 12 else now.year
        s_next = neis_api.get_monthly_schedule(office, code, next_year, next_month, api_key)
        schedule = s_this + s_next
        self.cached_schedule = schedule
        timetable = neis_api.get_timetable(office, code, sch_type, grade, class_num, today_ymd, api_key)

        def _update():
            if hasattr(self, "txt_meal") and self.txt_meal.winfo_exists():
                self.txt_meal.delete("1.0", "end")
                self.txt_meal.insert("1.0", f"[{meal.get('type', '중식')}]\n{meal.get('lunch', '급식 정보가 없습니다.')}\n\n열량: {meal.get('calorie', '-')}")

            if hasattr(self, "tree_timetable") and self.tree_timetable.winfo_exists():
                for item in self.tree_timetable.get_children():
                    self.tree_timetable.delete(item)
                for tb in timetable:
                    self.tree_timetable.insert("", "end", values=(f"{tb['period']}교시", tb["subject"]))
                if not timetable:
                    self.tree_timetable.insert("", "end", values=("-", "오늘 시간표 데이터가 없습니다."))

            self._refresh_combined_calendar()
            if hasattr(self, "ssampin_view"):
                try:
                    self.ssampin_view.refresh_all()
                except Exception:
                    pass

        try:
            if self.winfo_exists():
                self.after(0, _update)
        except Exception:
            pass

    # ==========================================
    # 학생 명렬표 & 생활기록부 & 위기 징후 케어
    # ==========================================
    def _refresh_students_tree(self):
        if not hasattr(self, "tree_students") or not self.tree_students.winfo_exists():
            return
        for item in self.tree_students.get_children():
            self.tree_students.delete(item)
        for s in self.students:
            s_name = mask_name(s.get("name", "")) if self.privacy_mode else s.get("name", "")
            try:
                self.tree_students.insert("", "end", iid=s["id"], values=(s.get("num", ""), s_name, s.get("gender", ""), s.get("role", "")))
            except Exception:
                pass
        if hasattr(self, "lbl_student_count") and self.lbl_student_count.winfo_exists():
            self.lbl_student_count.configure(text=f"등록 학생: {len(self.students)}명")

    def _show_student_records_modal(self):
        """학생 명렬표 클릭/더블클릭 시 전체 생기부 누가기록 팝업 모달 표시"""
        sel = self.tree_students.selection()
        if not sel:
            messagebox.showinfo("안내", "누가기록을 확인할 학생을 명렬표에서 선택해 주세요.", parent=self)
            return
        sid = sel[0]
        s = next((st for st in self.students if st["id"] == sid), None)
        if not s:
            return
        StudentRecordsModal(self, s, self.privacy_mode)

    def _on_select_student(self, event):
        sel = self.tree_students.selection()
        if not sel:
            return
        sid = sel[0]
        self.selected_student_id = sid
        s = next((st for st in self.students if st["id"] == sid), None)
        if not s:
            return

        s_name = mask_name(s.get("name", "")) if self.privacy_mode else s.get("name", "")
        self.lbl_selected_student.configure(text=f"선택: {s.get('grade')}학년 {s.get('class_num')}반 {s.get('num')}번 {s_name}")
        self.txt_student_memo.delete("1.0", "end")
        self.txt_student_memo.insert("1.0", s.get("memos", ""))
        self._load_category_record(s, self.combo_category.get())
        self._update_student_risk_assessment(s)

    def _on_change_category(self, event=None):
        if not self.selected_student_id:
            return
        s = next((st for st in self.students if st["id"] == self.selected_student_id), None)
        if s:
            self._load_category_record(s, self.combo_category.get())

    def _load_category_record(self, student_obj, cat_name):
        records = student_obj.get("generated_records", {})
        rec = records.get(cat_name, {})
        txt = rec.get("text", "") if isinstance(rec, dict) else str(rec)
        self.txt_record_result.delete("1.0", "end")
        self.txt_record_result.insert("1.0", txt)
        self._update_byte_counter()

    def _on_memo_changed(self, event=None):
        if not self.selected_student_id:
            return
        s = next((st for st in self.students if st["id"] == self.selected_student_id), None)
        if s:
            s["memos"] = self.txt_student_memo.get("1.0", "end-1c")
            student_manager.save_students_data(self.students)
            self._update_student_risk_assessment(s)

    def _on_record_text_changed(self, event=None):
        self._update_byte_counter()

    def _update_byte_counter(self):
        text = self.txt_record_result.get("1.0", "end-1c")
        b_info = gemini_client.calculate_neis_bytes(text)
        self.lbl_byte_counter.configure(text=f"글자수: {b_info['chars']}자 | 바이트: {b_info['bytes']}B (한글 {b_info['korean']}자)")

    def _save_current_record(self):
        if not self.selected_student_id:
            messagebox.showinfo("안내", "학생을 먼저 선택해 주세요.")
            return
        s = next((st for st in self.students if st["id"] == self.selected_student_id), None)
        if not s:
            return
        cat = self.combo_category.get()
        txt = self.txt_record_result.get("1.0", "end-1c")
        b_info = gemini_client.calculate_neis_bytes(txt)
        if "generated_records" not in s:
            s["generated_records"] = {}
        s["generated_records"][cat] = {
            "text": txt,
            "bytes": b_info["bytes"],
            "chars": b_info["chars"],
            "updated_at": time.strftime("%Y-%m-%d %H:%M"),
        }
        student_manager.save_students_data(self.students)
        ToastNotification.show(self, f"[{cat}] 문안이 저장되었습니다.")

    def _generate_gemini_record(self):
        if not self.selected_student_id:
            messagebox.showwarning("안내", "생활기록부를 생성할 학생을 먼저 선택해 주세요.")
            return
        api_key = self.cfg.get("gemini_api_key", "").strip()
        if not api_key:
            messagebox.showwarning("API Key 필요", "[환경설정] 탭에서 Gemini API Key를 먼저 입력해 주세요.")
            self.show_page("settings")
            return

        s = next((st for st in self.students if st["id"] == self.selected_student_id), None)
        if not s:
            return

        cat = self.combo_category.get()
        memo = self.txt_student_memo.get("1.0", "end-1c")
        subj = self.cfg.get("subject", "공통국어")
        model = self.cfg.get("gemini_model", "gemini-2.5-flash-lite")

        byte_map = {"500자 (약1500B)": 1500, "300자 (약900B)": 900, "700자 (약2100B)": 2100}
        target_b = byte_map.get(self.combo_bytes.get(), 1500)

        self.btn_generate_gemini.configure(state="disabled", text="생성 중...")
        self.lbl_gemini_status.configure(text="생활기록부 문구를 작성하고 있습니다...", fg=Colors.PRIMARY)

        def _worker():
            ok, result, meta = gemini_client.generate_student_record(
                api_key=api_key,
                category=cat,
                student_info=s,
                memo_records=memo,
                subject=subj,
                target_bytes=target_b,
                model_name=model,
            )

            def _done():
                self.btn_generate_gemini.configure(state="normal", text="생기부 생성 (Ctrl+Enter)")
                if ok:
                    self.lbl_gemini_status.configure(text="생성 완료 (기재요령 검증 통과)", fg=Colors.SUCCESS)
                    self.txt_record_result.delete("1.0", "end")
                    self.txt_record_result.insert("1.0", result)
                    self._update_byte_counter()

                    if "generated_records" not in s:
                        s["generated_records"] = {}
                    s["generated_records"][cat] = {
                        "text": result,
                        "bytes": meta.get("bytes", 0),
                        "chars": meta.get("chars", 0),
                        "model": meta.get("model", model),
                        "updated_at": time.strftime("%Y-%m-%d %H:%M"),
                    }
                    student_manager.save_students_data(self.students)
                    ToastNotification.show(self, "생기부 문안 작성이 완료되었습니다.")
                else:
                    self.lbl_gemini_status.configure(text="생성 실패", fg=Colors.DANGER)
                    messagebox.showerror("생성 오류", result)

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def _copy_record_to_clipboard(self):
        txt = self.txt_record_result.get("1.0", "end-1c").strip()
        if not txt:
            messagebox.showinfo("안내", "복사할 내용이 없습니다.")
            return
        self.clipboard_clear()
        self.clipboard_append(txt)
        ToastNotification.show(self, "생기부 문안이 복사되었습니다. 나이스에 붙여넣기(Ctrl+V)하세요.")

    def _download_sample_csv(self):
        dest = filedialog.asksaveasfilename(title="양식 CSV 저장", defaultextension=".csv", initialfile="학생명렬표_기본양식.csv", filetypes=[("CSV 파일", "*.csv")])
        if dest:
            ok = student_manager.export_sample_template(dest)
            if ok:
                ToastNotification.show(self, "기본 양식이 저장되었습니다.")

    def _upload_roster_csv(self):
        f = filedialog.askopenfilename(title="학생 명렬표 CSV 선택", filetypes=[("CSV 파일", "*.csv"), ("모든 파일", "*.*")])
        if f:
            ok, students, msg = student_manager.parse_csv_roster(f)
            if ok:
                self.students = students
                self._refresh_students_tree()
                ToastNotification.show(self, f"학생 {len(students)}명이 등록되었습니다.")
            else:
                messagebox.showerror("업로드 실패", msg)

    def _export_records_csv(self):
        cat = self.combo_category.get()
        dest = filedialog.asksaveasfilename(title="나이스 일괄 등록용 CSV 저장", defaultextension=".csv", initialfile=f"생기부_{cat}_일괄등록.csv", filetypes=[("CSV 파일", "*.csv")])
        if dest:
            ok = student_manager.export_records_to_csv(self.students, cat, dest)
            if ok:
                ToastNotification.show(self, "CSV 파일로 내보냈습니다.")

    # ==========================================
    # 스마트 메모 & Gmail 발송 (누적 저장 & 옵시디언 연동)
    # ==========================================
    def _refresh_memo_list(self, select_id: str = None):
        if not hasattr(self, "tree_memos") or not self.tree_memos.winfo_exists():
            return
        self.tree_memos.delete(*self.tree_memos.get_children())
        memos = memo_manager.get_all_memos()
        for m in memos:
            m_id = m.get("id", "")
            d_str = m.get("date", "")[:10]
            t_str = m.get("title", "무제 메모")
            self.tree_memos.insert("", "end", iid=m_id, values=(d_str, t_str))

        if select_id and self.tree_memos.exists(select_id):
            self.tree_memos.selection_set(select_id)
            self.tree_memos.see(select_id)
            self._load_memo_detail(select_id)
        elif not select_id and memos:
            first_id = memos[0].get("id")
            if self.tree_memos.exists(first_id):
                self.tree_memos.selection_set(first_id)
                self._load_memo_detail(first_id)
        else:
            self._new_memo()

    def _load_memo_detail(self, note_id: str):
        self.current_memo_id = note_id
        memos = memo_manager.get_all_memos()
        target = next((m for m in memos if m.get("id") == note_id), None)
        if target:
            if hasattr(self, "entry_memo_title"):
                self.entry_memo_title.delete(0, "end")
                self.entry_memo_title.insert(0, target.get("title", ""))
            if hasattr(self, "txt_quick_memo"):
                self.txt_quick_memo.delete("1.0", "end")
                self.txt_quick_memo.insert("1.0", target.get("content", ""))

    def _on_memo_selected(self, event=None):
        sel = self.tree_memos.selection()
        if sel:
            self._load_memo_detail(sel[0])

    def _new_memo(self):
        self.current_memo_id = None
        if hasattr(self, "tree_memos") and self.tree_memos.winfo_exists():
            for s in self.tree_memos.selection():
                self.tree_memos.selection_remove(s)
        if hasattr(self, "entry_memo_title"):
            self.entry_memo_title.delete(0, "end")
            self.entry_memo_title.focus_set()
        if hasattr(self, "txt_quick_memo"):
            self.txt_quick_memo.delete("1.0", "end")

    def _save_local_memo_explicit(self):
        title = self.entry_memo_title.get().strip() if hasattr(self, "entry_memo_title") else ""
        content = self.txt_quick_memo.get("1.0", "end-1c").strip() if hasattr(self, "txt_quick_memo") else ""
        if not content:
            ToastNotification.show(self, "저장할 메모 내용을 입력해주세요.")
            return

        saved = memo_manager.save_or_accumulate_memo(content, title, self.current_memo_id)
        if saved:
            self.current_memo_id = saved.get("id")
            self._refresh_memo_list(select_id=self.current_memo_id)
            if hasattr(self, "txt_brief_memo"):
                self.txt_brief_memo.delete("1.0", "end")
                self.txt_brief_memo.insert("1.0", content)
            self._update_kpi_counts()
            ToastNotification.show(self, "메모가 누적 저장되었습니다 (옵시디언 그래프 반영)")

    def _delete_selected_memo(self):
        if not self.current_memo_id:
            messagebox.showinfo("안내", "삭제할 메모를 먼저 선택해주세요.", parent=self)
            return
        if messagebox.askyesno("메모 삭제", "선택한 메모를 삭제하시겠습니까?\n삭제된 메모는 옵시디언 그래프에서도 제거됩니다.", parent=self):
            memo_manager.delete_memo(self.current_memo_id)
            self.current_memo_id = None
            self._new_memo()
            self._refresh_memo_list()
            ToastNotification.show(self, "메모가 삭제되었습니다.")

    def _on_quick_memo_changed(self, event=None):
        text = self.txt_quick_memo.get("1.0", "end-1c")
        if hasattr(self, "txt_brief_memo"):
            self.txt_brief_memo.delete("1.0", "end")
            self.txt_brief_memo.insert("1.0", text)
        self._update_kpi_counts()

    def _export_local_memo_md(self):
        text = self.txt_quick_memo.get("1.0", "end-1c").strip()
        if not text:
            messagebox.showinfo("안내", "내보낼 메모 내용이 없습니다.", parent=self)
            return
        f = filedialog.asksaveasfilename(
            defaultextension=".md",
            filetypes=[("Markdown 파일", "*.md"), ("텍스트 파일", "*.txt"), ("모든 파일", "*.*")],
            initialfile=f"스마트교직메모_{datetime.now().strftime('%Y%m%d')}.md"
        )
        if f:
            Path(f).write_text(text, encoding="utf-8")
            ToastNotification.show(self, "로컬 마크다운 파일로 내보내기가 완료되었습니다!")

    def _send_memo_via_gmail(self):
        to_email = self.entry_gmail_to.get().strip()
        memo_text = self.txt_quick_memo.get("1.0", "end-1c").strip()
        if not memo_text:
            messagebox.showwarning("내용 없음", "발송할 노트 내용이 비어 있습니다.")
            return

        if to_email:
            self.cfg["gmail_recipient"] = to_email
            config_manager.save_config({"gmail_recipient": to_email})

        ok, msg = gmail_sender.send_note_via_gmail(to_email, "[스마트 교직노트 발송]", memo_text)
        if ok:
            ToastNotification.show(self, "지메일 편지쓰기 화면이 열렸습니다.")
        else:
            messagebox.showerror("오류", msg)

    def _add_todo_item(self):
        txt = self.entry_new_todo.get().strip()
        if txt:
            memo_manager.add_todo(txt)
            self.entry_new_todo.delete(0, "end")
            self._refresh_todo_tree()
            self._update_kpi_counts()

    def _refresh_todo_tree(self):
        if not hasattr(self, "tree_todo") or not self.tree_todo.winfo_exists():
            return
        for item in self.tree_todo.get_children():
            self.tree_todo.delete(item)
        data = memo_manager.load_memo_data()
        for t in data.get("todos", []):
            st = "✓ 완료" if t.get("done") else "대기"
            try:
                self.tree_todo.insert("", "end", iid=str(t["id"]), values=(st, t.get("text", ""), t.get("date", "")))
            except Exception:
                pass

    def _toggle_selected_todo(self, event=None):
        sel = self.tree_todo.selection()
        if sel:
            tid = int(sel[0])
            memo_manager.toggle_todo(tid)
            self._refresh_todo_tree()
            self._update_kpi_counts()

    def _delete_selected_todo(self):
        sel = self.tree_todo.selection()
        if sel:
            tid = int(sel[0])
            memo_manager.delete_todo(tid)
            self._refresh_todo_tree()
            self._update_kpi_counts()

    # ==========================================
    # 환경설정 저장 & 학교 검색
    # ==========================================
    def _search_school_dialog(self):
        q = self.entry_school_name.get().strip()
        if not q:
            messagebox.showinfo("안내", "학교명을 2글자 이상 입력하세요.")
            return
        results = neis_api.search_school(q, self.entry_office_code.get().strip())
        if not results:
            messagebox.showinfo("결과 없음", f"'{q}'에 해당하는 학교를 찾을 수 없습니다.")
            return

        dlg = tk.Toplevel(self)
        dlg.title("학교 검색 결과")
        dlg.geometry("540x360")
        dlg.attributes("-topmost", True)

        tree = ttk.Treeview(dlg, columns=("name", "code", "office", "type"), show="headings")
        tree.heading("name", text="학교명")
        tree.heading("code", text="학교코드")
        tree.heading("office", text="교육청")
        tree.heading("type", text="구분")
        tree.column("name", width=170)
        tree.column("code", width=85)
        tree.column("office", width=120)
        tree.column("type", width=80)
        tree.pack(fill="both", expand=True, padx=10, pady=10)

        for r in results:
            tree.insert("", "end", values=(r["school_name"], r["school_code"], r["office_name"], r["school_type"]))

        def _select():
            sel = tree.selection()
            if sel:
                v = tree.item(sel[0])["values"]
                self.entry_school_name.delete(0, "end")
                self.entry_school_name.insert(0, str(v[0]))
                self.entry_school_code.delete(0, "end")
                self.entry_school_code.insert(0, str(v[1]))
                dlg.destroy()

        PrimaryButton(dlg, text="선택 적용", command=_select).pack(pady=6)

    def _save_settings(self):
        updates = {
            "school_name": self.entry_school_name.get().strip(),
            "office_code": self.entry_office_code.get().strip(),
            "school_code": self.entry_school_code.get().strip(),
            "grade": self.entry_grade.get().strip(),
            "class_num": self.entry_class.get().strip(),
            "subject": self.entry_subject.get().strip(),
            "contact": self.entry_cfg_contact.get().strip(),
            "approval_line": self.entry_cfg_apprline.get().strip(),
            "gmail_recipient": self.entry_cfg_gmail.get().strip(),
            "gemini_api_key": self.entry_gemini_key.get().strip(),
            "gemini_model": self.combo_gemini_model.get().strip(),
        }
        self.cfg = config_manager.save_config(updates)
        self.entry_bokmu_contact.delete(0, "end")
        self.entry_bokmu_contact.insert(0, self.cfg.get("contact", "010-1234-5678"))
        self.entry_bokmu_apprline.delete(0, "end")
        self.entry_bokmu_apprline.insert(0, self.cfg.get("approval_line", "기본결재선"))
        self.entry_gmail_to.delete(0, "end")
        self.entry_gmail_to.insert(0, self.cfg.get("gmail_recipient", ""))
        ToastNotification.show(self, "설정이 저장되고 새 데이터로 동기화되었습니다.")
        threading.Thread(target=self._fetch_neis_data_thread, daemon=True).start()

    def _create_tray_image(self):
        try:
            image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            dc = ImageDraw.Draw(image)
            dc.ellipse([2, 2, 62, 62], fill="#080E1A", outline="#00F0FF", width=3)
            dc.ellipse([14, 14, 50, 50], outline="#38BDF8", width=2)
            dc.ellipse([24, 24, 40, 40], fill="#00F0FF")
            return image
        except Exception:
            return None

    def _init_tray_icon(self):
        """시스템 트레이 아이콘 초기화 (스레드 충돌 및 프리징 방지 안전 격리)"""
        if not HAVE_PYSTRAY:
            self.tray_icon = None
            return
        # 환경설정에서 트레이 기능 사용 여부 (기본값 True이나 실패 시 안전 폴백)
        try:
            img = self._create_tray_image()
            if not img:
                self.tray_icon = None
                return
            menu = pystray.Menu(
                pystray.MenuItem("대시보드 열기", lambda icon, item: self.after(0, self._restore_from_tray), default=True),
                pystray.MenuItem("오늘의 학사일정", lambda icon, item: self.after(0, lambda: (self._restore_from_tray(), self.show_page("calendar")))),
                pystray.MenuItem("교사용 툴킷 열기", lambda icon, item: self.after(0, lambda: (self._restore_from_tray(), self.show_page("teacher_toolkit")))),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("프로그램 완전 종료", lambda icon, item: self.after(0, self._quit_app))
            )
            self.tray_icon = pystray.Icon("edufine_dashboard", img, "모두의 에듀파인 스마트 대시보드", menu)
            
            def _run_tray():
                try:
                    self.tray_icon.run()
                except Exception:
                    self.tray_icon = None

            t = threading.Thread(target=_run_tray, daemon=True)
            t.start()
        except Exception:
            self.tray_icon = None

    def _restore_from_tray(self):
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
            self.attributes("-topmost", self.cfg.get("always_on_top", True))
        except Exception:
            pass

    def _quit_app(self):
        try:
            self.cfg["geometry_full"] = self.geometry()
            config_manager.save_config({"geometry_full": self.cfg.get("geometry_full")})
        except Exception:
            pass
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
            self.tray_icon = None
        try:
            self.destroy()
        except Exception:
            sys.exit(0)

    def _on_close(self):
        """닫기 버튼 클릭 시 안전 종료 또는 트레이 보관"""
        try:
            self.cfg["geometry_full"] = self.geometry()
            config_manager.save_config({"geometry_full": self.cfg.get("geometry_full")})
        except Exception:
            pass

        if self.tray_icon:
            try:
                self.withdraw()
                self.tray_icon.notify("대시보드가 트레이로 내려갔습니다.\n더블클릭하면 다시 열립니다.", "모두의 에듀파인")
                return
            except Exception:
                self.tray_icon = None

        # 트레이가 없거나 실패 시 정상 종료하여 백그라운드 좀비 프로세스 방지
        self._quit_app()


def run_app():
    app = EduFineSmartDashboard()
    app.mainloop()


if __name__ == "__main__":
    run_app()
