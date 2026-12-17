# -*- coding: utf-8 -*-
"""모두의 대시보드 - 종합적 시간표 관리 다이얼로그 (modu_timetable_dialogs.py)
1. 시간표(수업) 교체 시스템 다이얼로그
2. 협의회 시간 선정 도움 시스템 다이얼로그 (공통 공강 분석 & 추천)
3. 특별실 사용 신청 및 예약 현황 다이얼로그
"""

import tkinter as tk
from datetime import datetime, date, timedelta
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Optional

from dashboard_core.timetable_system import (
    DAYS,
    PERIOD_TIMES,
    SPECIAL_ROOM_LIST,
    get_timetable_system,
)
from .design_tokens import Colors, Fonts


# =============================================================================
# 1. 시간표 교체 시스템 다이얼로그
# =============================================================================
class TimetableExchangeDialog(tk.Toplevel):
    """교사 간 수업 맞교환 및 결·보강 신청 다이얼로그"""

    def __init__(self, parent, default_teacher: str = "박창순"):
        super().__init__(parent)
        self.title("🔄 수업 시간표 교체 및 결·보강 관리 시스템")
        self.geometry("780x640")
        self.minsize(720, 580)
        self.configure(bg="#080E1C")
        self.attributes("-topmost", True)

        self.ts = get_timetable_system()
        self.teachers = self.ts.get_all_teacher_names()
        self.default_teacher = default_teacher

        self._build_ui()
        self._refresh_history()

    def _build_ui(self):
        # 상단 헤더
        hdr = tk.Frame(self, bg="#0C1A30", padx=20, pady=14)
        hdr.pack(fill="x")

        tk.Label(
            hdr,
            text="🔄 수업 시간표 맞교환 & 결·보강 신청 시스템",
            font=("Pretendard", 14, "bold"),
            fg=Colors.PRIMARY,
            bg="#0C1A30",
        ).pack(anchor="w")
        tk.Label(
            hdr,
            text="교사 간 수업을 맞교환할 때 상호 수업 유무를 자동 감지하여 충돌을 방지하고 교체 확인서를 발행합니다.",
            font=Fonts.CAPTION,
            fg=Colors.TEXT_MUTED,
            bg="#0C1A30",
        ).pack(anchor="w", pady=(2, 0))

        # 메인 컨테이너
        container = tk.Frame(self, bg="#080E1C", padx=16, pady=12)
        container.pack(fill="both", expand=True)

        # 2분할 카드: [교사 A (신청자)] vs [교사 B (교체 상대)]
        cards_row = tk.Frame(container, bg="#080E1C")
        cards_row.pack(fill="x", pady=(0, 12))

        # 카드 A
        card_a = tk.Frame(cards_row, bg="#0D182E", highlightbackground=Colors.BORDER_CYAN, highlightthickness=1, padx=14, pady=12)
        card_a.pack(side="left", fill="both", expand=True, padx=(0, 6))

        tk.Label(card_a, text="👤 교사 A (신청자)", font=Fonts.BODY_BOLD, fg=Colors.PRIMARY, bg="#0D182E").pack(anchor="w", pady=(0, 8))

        row_a1 = tk.Frame(card_a, bg="#0D182E")
        row_a1.pack(fill="x", pady=2)
        tk.Label(row_a1, text="교사 성명:", font=Fonts.CAPTION, fg=Colors.TEXT, bg="#0D182E", width=8, anchor="w").pack(side="left")
        self.var_teacher_a = tk.StringVar(value=self.default_teacher if self.default_teacher in self.teachers else (self.teachers[0] if self.teachers else ""))
        cb_a = ttk.Combobox(row_a1, textvariable=self.var_teacher_a, values=self.teachers, state="readonly", width=14)
        cb_a.pack(side="left")
        cb_a.bind("<<ComboboxSelected>>", lambda e: self._on_teacher_a_changed())

        row_a2 = tk.Frame(card_a, bg="#0D182E")
        row_a2.pack(fill="x", pady=4)
        tk.Label(row_a2, text="원래 수업:", font=Fonts.CAPTION, fg=Colors.TEXT, bg="#0D182E", width=8, anchor="w").pack(side="left")
        self.var_day_a = tk.StringVar(value="월")
        ttk.Combobox(row_a2, textvariable=self.var_day_a, values=DAYS, state="readonly", width=4).pack(side="left", padx=(0, 4))
        self.var_period_a = tk.IntVar(value=1)
        ttk.Combobox(row_a2, textvariable=self.var_period_a, values=list(range(1, 9)), state="readonly", width=3).pack(side="left", padx=(0, 4))
        tk.Label(row_a2, text="교시", font=Fonts.CAPTION, fg=Colors.TEXT, bg="#0D182E").pack(side="left")

        self.lbl_subject_a = tk.Label(card_a, text="수업 정보 확인 중...", font=Fonts.TINY, fg=Colors.ACCENT_GLOW, bg="#0D182E")
        self.lbl_subject_a.pack(anchor="w", pady=(4, 0))

        # 카드 B
        card_b = tk.Frame(cards_row, bg="#0D182E", highlightbackground=Colors.BORDER_CYAN, highlightthickness=1, padx=14, pady=12)
        card_b.pack(side="right", fill="both", expand=True, padx=(6, 0))

        tk.Label(card_b, text="👥 교사 B (교체 상대)", font=Fonts.BODY_BOLD, fg=Colors.ACCENT_GLOW, bg="#0D182E").pack(anchor="w", pady=(0, 8))

        row_b1 = tk.Frame(card_b, bg="#0D182E")
        row_b1.pack(fill="x", pady=2)
        tk.Label(row_b1, text="교사 성명:", font=Fonts.CAPTION, fg=Colors.TEXT, bg="#0D182E", width=8, anchor="w").pack(side="left")
        default_b = self.teachers[1] if len(self.teachers) > 1 else ""
        self.var_teacher_b = tk.StringVar(value=default_b)
        cb_b = ttk.Combobox(row_b1, textvariable=self.var_teacher_b, values=self.teachers, state="readonly", width=14)
        cb_b.pack(side="left")
        cb_b.bind("<<ComboboxSelected>>", lambda e: self._on_teacher_b_changed())

        row_b2 = tk.Frame(card_b, bg="#0D182E")
        row_b2.pack(fill="x", pady=4)
        tk.Label(row_b2, text="교체 수업:", font=Fonts.CAPTION, fg=Colors.TEXT, bg="#0D182E", width=8, anchor="w").pack(side="left")
        self.var_day_b = tk.StringVar(value="화")
        ttk.Combobox(row_b2, textvariable=self.var_day_b, values=DAYS, state="readonly", width=4).pack(side="left", padx=(0, 4))
        self.var_period_b = tk.IntVar(value=1)
        ttk.Combobox(row_b2, textvariable=self.var_period_b, values=list(range(1, 9)), state="readonly", width=3).pack(side="left", padx=(0, 4))
        tk.Label(row_b2, text="교시", font=Fonts.CAPTION, fg=Colors.TEXT, bg="#0D182E").pack(side="left")

        self.lbl_subject_b = tk.Label(card_b, text="수업 정보 확인 중...", font=Fonts.TINY, fg=Colors.ACCENT_GLOW, bg="#0D182E")
        self.lbl_subject_b.pack(anchor="w", pady=(4, 0))

        # 사유 및 신청 바
        action_bar = tk.Frame(container, bg="#0D182E", padx=12, pady=10)
        action_bar.pack(fill="x", pady=(0, 10))

        tk.Label(action_bar, text="교체 사유:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#0D182E").pack(side="left")
        self.entry_reason = tk.Entry(action_bar, font=Fonts.CAPTION, bg="#060A14", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=28)
        self.entry_reason.insert(0, "관외 출장 및 교직 연수 참석")
        self.entry_reason.pack(side="left", padx=8, ipady=3)

        btn_swap = tk.Button(
            action_bar,
            text="⚡ 충돌 검사 및 교체 신청",
            font=Fonts.CAPTION_BOLD,
            bg=Colors.PRIMARY,
            fg="#050811",
            relief="flat",
            bd=0,
            padx=14,
            pady=4,
            cursor="hand2",
            command=self._do_swap,
        )
        btn_swap.pack(side="right")

        # 결과 알림 / 충돌 경고 라벨
        self.lbl_swap_alert = tk.Label(container, text="", font=Fonts.CAPTION_BOLD, fg=Colors.WARNING, bg="#080E1C", wraplength=700, justify="left")
        self.lbl_swap_alert.pack(anchor="w", pady=(0, 8))

        # 하단: 최근 교체 이력 리스트
        tk.Label(container, text="📋 최근 수업 교체 및 결·보강 신청 이력", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#080E1C").pack(anchor="w", pady=(4, 2))

        columns = ("id", "date", "teacher_a", "slot_a", "teacher_b", "slot_b", "reason", "status")
        self.tree_history = ttk.Treeview(container, columns=columns, show="headings", height=7)
        self.tree_history.heading("id", text="신청번호")
        self.tree_history.heading("date", text="신청일시")
        self.tree_history.heading("teacher_a", text="교사 A")
        self.tree_history.heading("slot_a", text="기존 수업")
        self.tree_history.heading("teacher_b", text="교사 B")
        self.tree_history.heading("slot_b", text="교체 수업")
        self.tree_history.heading("reason", text="사유")
        self.tree_history.heading("status", text="상태")

        self.tree_history.column("id", width=100, anchor="center")
        self.tree_history.column("date", width=110, anchor="center")
        self.tree_history.column("teacher_a", width=70, anchor="center")
        self.tree_history.column("slot_a", width=110, anchor="w")
        self.tree_history.column("teacher_b", width=70, anchor="center")
        self.tree_history.column("slot_b", width=110, anchor="w")
        self.tree_history.column("reason", width=130, anchor="w")
        self.tree_history.column("status", width=70, anchor="center")
        self.tree_history.pack(fill="both", expand=True)

        self._on_teacher_a_changed()
        self._on_teacher_b_changed()

    def _on_teacher_a_changed(self):
        t_name = self.var_teacher_a.get()
        weekly = self.ts.get_teacher_weekly(t_name)
        d = self.var_day_a.get()
        p = self.var_period_a.get()
        lesson = next((x for x in weekly.get(d, []) if x["period"] == p), None)
        sub = lesson["subject"] if lesson else "공강"
        cls = lesson.get("class", "") if lesson else ""
        self.lbl_subject_a.configure(text=f"현재 상태: [{d}요일 {p}교시] {sub} {cls}")

    def _on_teacher_b_changed(self):
        t_name = self.var_teacher_b.get()
        weekly = self.ts.get_teacher_weekly(t_name)
        d = self.var_day_b.get()
        p = self.var_period_b.get()
        lesson = next((x for x in weekly.get(d, []) if x["period"] == p), None)
        sub = lesson["subject"] if lesson else "공강"
        cls = lesson.get("class", "") if lesson else ""
        self.lbl_subject_b.configure(text=f"현재 상태: [{d}요일 {p}교시] {sub} {cls}")

    def _do_swap(self):
        ta = self.var_teacher_a.get()
        da = self.var_day_a.get()
        pa = self.var_period_a.get()

        tb = self.var_teacher_b.get()
        db = self.var_day_b.get()
        pb = self.var_period_b.get()

        reason = self.entry_reason.get().strip()

        if ta == tb and da == db and pa == pb:
            messagebox.showwarning("입력 오류", "동일한 교사의 동일 시간대로는 교체할 수 없습니다.")
            return

        res = self.ts.request_timetable_swap(ta, da, pa, tb, db, pb, reason)
        if res["has_conflict"]:
            self.lbl_swap_alert.configure(
                text=" ".join(res["warnings"]), fg=Colors.WARNING
            )
            if not messagebox.askyesno("충돌 감지", f"수업 중복 충돌 경고가 있습니다:\n\n" + "\n".join(res["warnings"]) + "\n\n그래도 계속 진행하시겠습니까?"):
                return
        else:
            self.lbl_swap_alert.configure(
                text="✅ 충돌 없음: 양측 교사의 수업 시간표가 상호 호환됩니다.", fg=Colors.SUCCESS
            )

        self._refresh_history()
        messagebox.showinfo(
            "신청 완료",
            f"수업 교체 신청이 정상 접수되었습니다!\n\n"
            f"• 신청자: {ta} ({da}요일 {pa}교시)\n"
            f"• 교체상대: {tb} ({db}요일 {pb}교시)\n"
            f"• 사유: {reason}"
        )

    def _refresh_history(self):
        for item in self.tree_history.get_children():
            self.tree_history.delete(item)

        history = self.ts.get_exchange_history()
        for h in history:
            slot_a = f"{h['day_a']} {h['period_a']}교시 ({h.get('subject_a', '')})"
            slot_b = f"{h['day_b']} {h['period_b']}교시 ({h.get('subject_b', '')})"
            self.tree_history.insert(
                "",
                "end",
                values=(
                    h["id"][-8:],
                    h["created_at"],
                    h["teacher_a"],
                    slot_a,
                    h["teacher_b"],
                    slot_b,
                    h.get("reason", ""),
                    h.get("status", "완료"),
                ),
            )


# =============================================================================
# 2. 협의회 시간 선정 도움 시스템 다이얼로그
# =============================================================================
class MeetingTimeFinderDialog(tk.Toplevel):
    """선택된 교사들의 공통 공강 시간 자동 계산 및 추천 다이얼로그"""

    def __init__(self, parent):
        super().__init__(parent)
        self.title("🤝 협의회 시간 선정 도움 시스템 (공통 공강 레이더)")
        self.geometry("820x620")
        self.minsize(740, 540)
        self.configure(bg="#080E1C")
        self.attributes("-topmost", True)

        self.ts = get_timetable_system()
        self.teachers = self.ts.get_all_teacher_names()
        self.checkbox_vars: Dict[str, tk.BooleanVar] = {}

        self._build_ui()

    def _build_ui(self):
        hdr = tk.Frame(self, bg="#0C1A30", padx=20, pady=14)
        hdr.pack(fill="x")

        tk.Label(
            hdr,
            text="🤝 협의회 시간 선정 도움 시스템 (공통 공강 분석)",
            font=("Pretendard", 14, "bold"),
            fg=Colors.PRIMARY,
            bg="#0C1A30",
        ).pack(anchor="w")
        tk.Label(
            hdr,
            text="협의회에 참석할 교사들을 선택하면, 나이스 전교사 시간표 데이터를 분석하여 전원 공강 또는 최적의 회의 시간을 추천합니다.",
            font=Fonts.CAPTION,
            fg=Colors.TEXT_MUTED,
            bg="#0C1A30",
        ).pack(anchor="w", pady=(2, 0))

        panes = tk.PanedWindow(self, orient="horizontal", bg="#080E1C", sashrelief="flat", bd=0)
        panes.pack(fill="both", expand=True, padx=14, pady=12)

        # 좌측: 교사 선택 패널 (체크박스 스크롤)
        left_frame = tk.Frame(panes, bg="#0D182E", padx=12, pady=10)
        panes.add(left_frame, minsize=240)

        row_top = tk.Frame(left_frame, bg="#0D182E")
        row_top.pack(fill="x", pady=(0, 6))
        tk.Label(row_top, text="👥 협의회 교사 선택", font=Fonts.BODY_BOLD, fg=Colors.PRIMARY, bg="#0D182E").pack(side="left")

        tk.Button(row_top, text="전체해제", font=Fonts.TINY, bg="#1E293B", fg="#E2E8F0", relief="flat", bd=0, padx=6, pady=2, command=self._deselect_all).pack(side="right")
        tk.Button(row_top, text="전체선택", font=Fonts.TINY, bg="#1E293B", fg="#E2E8F0", relief="flat", bd=0, padx=6, pady=2, command=self._select_all).pack(side="right", padx=3)

        # 교사 체크박스 스크롤 캔버스
        scroll_c = tk.Canvas(left_frame, bg="#0D182E", highlightthickness=0)
        scroll_bar = ttk.Scrollbar(left_frame, orient="vertical", command=scroll_c.yview)
        self.chk_container = tk.Frame(scroll_c, bg="#0D182E")

        self.chk_container.bind("<Configure>", lambda e: scroll_c.configure(scrollregion=scroll_c.bbox("all")))
        scroll_c.create_window((0, 0), window=self.chk_container, anchor="nw")
        scroll_c.configure(yscrollcommand=scroll_bar.set)

        scroll_c.pack(side="left", fill="both", expand=True)
        scroll_bar.pack(side="right", fill="y")

        # 기본 선택 예시 (박창순 포함 상위 4명)
        default_picks = ["박창순", "강성현", "권혜진", "김경진"]
        for t_name in self.teachers:
            var = tk.BooleanVar(value=(t_name in default_picks))
            self.checkbox_vars[t_name] = var
            chk = tk.Checkbutton(
                self.chk_container,
                text=t_name,
                variable=var,
                font=Fonts.CAPTION,
                fg="#E2E8F0",
                bg="#0D182E",
                selectcolor="#060A14",
                activebackground="#0D182E",
                activeforeground=Colors.PRIMARY,
                anchor="w",
            )
            chk.pack(fill="x", pady=1)

        # 우측: 추천 공통 공강 시간대 결과
        right_frame = tk.Frame(panes, bg="#080E1C", padx=12, pady=10)
        panes.add(right_frame, minsize=460)

        right_top = tk.Frame(right_frame, bg="#080E1C")
        right_top.pack(fill="x", pady=(0, 8))

        tk.Label(right_top, text="⚡ 최적 협의회 시간 추천 순위", font=Fonts.BODY_BOLD, fg=Colors.ACCENT_GLOW, bg="#080E1C").pack(side="left")

        btn_calc = tk.Button(
            right_top,
            text="🔍 공통 공강 분석 실행",
            font=Fonts.CAPTION_BOLD,
            bg=Colors.PRIMARY,
            fg="#050811",
            relief="flat",
            bd=0,
            padx=12,
            pady=4,
            cursor="hand2",
            command=self._analyze_free_times,
        )
        btn_calc.pack(side="right")

        self.lbl_selected_summary = tk.Label(right_frame, text="", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#080E1C")
        self.lbl_selected_summary.pack(anchor="w", pady=(0, 6))

        # 결과 트리뷰
        cols = ("rank", "slot", "time", "rate", "status", "busy")
        self.tree_res = ttk.Treeview(right_frame, columns=cols, show="headings", height=14)
        self.tree_res.heading("rank", text="추천")
        self.tree_res.heading("slot", text="요일·교시")
        self.tree_res.heading("time", text="시간대")
        self.tree_res.heading("rate", text="공강 비율")
        self.tree_res.heading("status", text="판정")
        self.tree_res.heading("busy", text="수업 있는 교사")

        self.tree_res.column("rank", width=50, anchor="center")
        self.tree_res.column("slot", width=90, anchor="center")
        self.tree_res.column("time", width=100, anchor="center")
        self.tree_res.column("rate", width=70, anchor="center")
        self.tree_res.column("status", width=90, anchor="center")
        self.tree_res.column("busy", width=160, anchor="w")
        self.tree_res.pack(fill="both", expand=True)

        self._analyze_free_times()

    def _select_all(self):
        for v in self.checkbox_vars.values():
            v.set(True)

    def _deselect_all(self):
        for v in self.checkbox_vars.values():
            v.set(False)

    def _analyze_free_times(self):
        selected = [name for name, var in self.checkbox_vars.items() if var.get()]
        if not selected:
            messagebox.showinfo("안내", "협의회에 참여할 교사를 최소 1명 이상 선택하세요.")
            return

        self.lbl_selected_summary.configure(
            text=f"선택된 참석 교사 ({len(selected)}명): {', '.join(selected[:7])}{' 외' if len(selected)>7 else ''}"
        )

        for item in self.tree_res.get_children():
            self.tree_res.delete(item)

        recs = self.ts.find_common_free_periods(selected)

        for idx, r in enumerate(recs[:25], 1):
            slot_str = f"{r['day']}요일 {r['period']}교시"
            rate_str = f"{r['free_count']}/{r['total_count']}"
            if r["is_all_free"]:
                status = "★ 전원 공강 (최적)"
            elif r["free_count"] == r["total_count"] - 1:
                status = "1명 수업 (협의가능)"
            else:
                status = f"{len(r['busy_teachers'])}명 수업"

            busy_str = ", ".join(r["busy_teachers"]) if r["busy_teachers"] else "없음 (전원 참석 가능)"

            self.tree_res.insert(
                "",
                "end",
                values=(
                    f"#{idx}",
                    slot_str,
                    r["time"],
                    rate_str,
                    status,
                    busy_str,
                ),
            )


# =============================================================================
# 3. 특별실 사용 신청 및 예약 관리 다이얼로그
# =============================================================================
class SpecialRoomBookingDialog(tk.Toplevel):
    """과학실, 컴퓨터실, 미술실, 음악실 등 특별실 사용 신청 다이얼로그"""

    def __init__(self, parent, default_teacher: str = "박창순"):
        super().__init__(parent)
        self.title("🏛️ 특별실 사용 신청 및 실시간 예약 현황")
        self.geometry("820x640")
        self.minsize(740, 560)
        self.configure(bg="#080E1C")
        self.attributes("-topmost", True)

        self.ts = get_timetable_system()
        self.default_teacher = default_teacher

        self._build_ui()
        self._refresh_bookings()

    def _build_ui(self):
        hdr = tk.Frame(self, bg="#0C1A30", padx=20, pady=14)
        hdr.pack(fill="x")

        tk.Label(
            hdr,
            text="🏛️ 특별실 사용 신청 및 예약 시스템",
            font=("Pretendard", 14, "bold"),
            fg=Colors.PRIMARY,
            bg="#0C1A30",
        ).pack(anchor="w")
        tk.Label(
            hdr,
            text="과학실, AI스마트실, 컴퓨터실, 미술·음악실 등의 사용 일정을 예약하고 중복 사용을 방지합니다.",
            font=Fonts.CAPTION,
            fg=Colors.TEXT_MUTED,
            bg="#0C1A30",
        ).pack(anchor="w", pady=(2, 0))

        container = tk.Frame(self, bg="#080E1C", padx=16, pady=12)
        container.pack(fill="both", expand=True)

        # 신청 폼 카드
        card_form = tk.Frame(container, bg="#0D182E", highlightbackground=Colors.BORDER_CYAN, highlightthickness=1, padx=16, pady=12)
        card_form.pack(fill="x", pady=(0, 12))

        tk.Label(card_form, text="📝 특별실 사용 신청서 작성", font=Fonts.BODY_BOLD, fg=Colors.PRIMARY, bg="#0D182E").pack(anchor="w", pady=(0, 8))

        row1 = tk.Frame(card_form, bg="#0D182E")
        row1.pack(fill="x", pady=3)

        tk.Label(row1, text="특별실명:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#0D182E", width=8, anchor="w").pack(side="left")
        self.var_room = tk.StringVar(value=SPECIAL_ROOM_LIST[0])
        cb_room = ttk.Combobox(row1, textvariable=self.var_room, values=SPECIAL_ROOM_LIST, state="readonly", width=22)
        cb_room.pack(side="left", padx=(0, 16))

        tk.Label(row1, text="신청일자:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#0D182E", width=8, anchor="w").pack(side="left")
        self.entry_date = tk.Entry(row1, font=Fonts.CAPTION, bg="#060A14", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=12)
        self.entry_date.insert(0, date.today().strftime("%Y-%m-%d"))
        self.entry_date.pack(side="left", padx=(0, 16), ipady=2)

        tk.Label(row1, text="교시:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#0D182E", width=5, anchor="w").pack(side="left")
        self.var_period = tk.IntVar(value=3)
        ttk.Combobox(row1, textvariable=self.var_period, values=list(range(1, 9)), state="readonly", width=4).pack(side="left", padx=(0, 4))
        tk.Label(row1, text="교시", font=Fonts.CAPTION, fg=Colors.TEXT, bg="#0D182E").pack(side="left")

        row2 = tk.Frame(card_form, bg="#0D182E")
        row2.pack(fill="x", pady=4)

        tk.Label(row2, text="신청교사:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#0D182E", width=8, anchor="w").pack(side="left")
        self.entry_teacher = tk.Entry(row2, font=Fonts.CAPTION, bg="#060A14", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=10)
        self.entry_teacher.insert(0, self.default_teacher)
        self.entry_teacher.pack(side="left", padx=(0, 16), ipady=2)

        tk.Label(row2, text="사용학급:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#0D182E", width=8, anchor="w").pack(side="left")
        self.entry_class = tk.Entry(row2, font=Fonts.CAPTION, bg="#060A14", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=10)
        self.entry_class.insert(0, "1-7")
        self.entry_class.pack(side="left", padx=(0, 16), ipady=2)

        tk.Label(row2, text="수업 목적/내용:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#0D182E").pack(side="left", padx=(0, 6))
        self.entry_purpose = tk.Entry(row2, font=Fonts.CAPTION, bg="#060A14", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=24)
        self.entry_purpose.insert(0, "과학 탐구 실험 및 모둠 활동")
        self.entry_purpose.pack(side="left", padx=(0, 10), ipady=2)

        btn_book = tk.Button(
            row2,
            text="✨ 사용 예약 신청",
            font=Fonts.CAPTION_BOLD,
            bg=Colors.PRIMARY,
            fg="#050811",
            relief="flat",
            bd=0,
            padx=12,
            pady=3,
            cursor="hand2",
            command=self._do_book,
        )
        btn_book.pack(side="right")

        # 현황 목록 테이블
        tk.Label(container, text="📋 특별실 실시간 예약 및 배정 현황", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#080E1C").pack(anchor="w", pady=(4, 2))

        cols = ("id", "room", "date", "period", "teacher", "class", "purpose")
        self.tree_books = ttk.Treeview(container, columns=cols, show="headings", height=11)
        self.tree_books.heading("id", text="예약번호")
        self.tree_books.heading("room", text="특별실명")
        self.tree_books.heading("date", text="예약일자")
        self.tree_books.heading("period", text="교시/시간")
        self.tree_books.heading("teacher", text="담당교사")
        self.tree_books.heading("class", text="학급")
        self.tree_books.heading("purpose", text="수업 목적 및 활동 내용")

        self.tree_books.column("id", width=90, anchor="center")
        self.tree_books.column("room", width=140, anchor="w")
        self.tree_books.column("date", width=95, anchor="center")
        self.tree_books.column("period", width=75, anchor="center")
        self.tree_books.column("teacher", width=80, anchor="center")
        self.tree_books.column("class", width=65, anchor="center")
        self.tree_books.column("purpose", width=220, anchor="w")
        self.tree_books.pack(fill="both", expand=True)

        # 하단 취소 바
        btm_bar = tk.Frame(container, bg="#080E1C")
        btm_bar.pack(fill="x", pady=(8, 0))

        tk.Button(
            btm_bar,
            text="선택 예약 취소",
            font=Fonts.TINY,
            bg="#1E293B",
            fg="#F87171",
            relief="flat",
            bd=0,
            padx=10,
            pady=4,
            command=self._cancel_selected,
        ).pack(side="left")

    def _do_book(self):
        room = self.var_room.get()
        b_date = self.entry_date.get().strip()
        period = self.var_period.get()
        teacher = self.entry_teacher.get().strip()
        cls_name = self.entry_class.get().strip()
        purpose = self.entry_purpose.get().strip()

        if not b_date or not teacher or not purpose:
            messagebox.showwarning("입력 필요", "일자, 담당교사, 수업 목적을 모두 입력하세요.")
            return

        res = self.ts.book_special_room(room, b_date, period, teacher, cls_name, purpose)
        if not res["success"]:
            messagebox.showerror("예약 불가", res["message"])
        else:
            messagebox.showinfo("예약 완료", f"{room} ({b_date} {period}교시) 예약이 완료되었습니다.")
            self._refresh_bookings()

    def _cancel_selected(self):
        sel = self.tree_books.selection()
        if not sel:
            messagebox.showinfo("안내", "취소할 예약을 목록에서 선택하세요.")
            return
        book_id = self.tree_books.item(sel[0])["values"][0]
        if messagebox.askyesno("예약 취소", "선택한 예약을 취소하시겠습니까?"):
            self.ts.cancel_special_room_booking(book_id)
            self._refresh_bookings()

    def _refresh_bookings(self):
        for item in self.tree_books.get_children():
            self.tree_books.delete(item)

        bookings = self.ts.get_special_room_bookings()
        bookings.sort(key=lambda x: (x.get("date", ""), x.get("period", 0)), reverse=True)

        for b in bookings:
            self.tree_books.insert(
                "",
                "end",
                values=(
                    b.get("id", "")[-8:],
                    b.get("room", ""),
                    b.get("date", ""),
                    f"{b.get('period', '')}교시",
                    b.get("teacher", ""),
                    b.get("class_name", ""),
                    b.get("purpose", ""),
                ),
            )
