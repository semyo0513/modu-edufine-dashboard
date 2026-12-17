# -*- coding: utf-8 -*-
"""모두의 대시보드 - 모두의 학피스 (한글 공문서·시험지·서식 자동화) 뷰 (page_hakffice.py)
1. 태그 서식 일괄 변환 (제목:, 네모:, 원:, 줄:, 참고:, 붙임:)
2. 공문서 원클릭 규격 상자 (3줄 제목 박스, 1페이지 표지, 3칸 참고/붙임 상자, 머릿말, 쪽번호, 누름틀)
3. 시험지 특화 도구 (배점 정밀 자동 계산, 문항 번호 순차 재배열)
4. 서식 개인화 도구 (동적 툴바 버튼 학습 및 재현)
5. PDF 도구 (합치기, 용량 줄이기, 발췌)
6. 세로형 슬림 패널 (한글 옆에 나란히 띄워두고 작업)
"""
import os
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from typing import Dict, Any, List

from .design_tokens import Colors, Fonts, Spacing
from .components import CardFrame, PrimaryButton, SecondaryButton, GhostButton, ToastNotification
from .page_hwp_automation import PageHwpAutomation
from dashboard_core.hakffice_engine import (
    HwpEngine,
    TagConverter,
    StyleLearningManager,
    HakfficePdfTools
)


AI_PROMPT_TEMPLATE = """당신은 HWP 문서 자동화 시스템 연동용 작성 AI입니다.
모든 답변은 pyhwp 및 모두의 학피스 태그 파서가 직접 읽어 처리할 수 있도록 다음 규칙만을 사용하여 작성하십시오.

* #, **, - 등 마크다운 서식을 절대 사용하지 마십시오.
* 제목은 제목:[내용]으로 작성합니다.
* 대항목은 네모:[내용]으로 작성합니다.
* 세부항목은 원:[내용]으로 작성합니다.
* 보조항목은 줄:[내용]으로 작성합니다.
* 참고사항은 참고:[내용]으로 작성합니다.
* 첨부자료는 붙임:[내용]으로 작성합니다.
* 인사말, 추가 설명, 안내 문구는 일체 출력하지 않으며 오직 위 태그 텍스트만 출력합니다."""


class TagRuleEditDialog(tk.Toplevel):
    """태그 서식 규칙 상세 편집 대화상자 (직접 편집 + 한글 선택 영역 서식 1클릭 복사)"""

    FONT_PRESETS = ["휴먼고딕", "HY헤드라인M", "휴먼명조", "함초롬돋움", "함초롬바탕", "나눔고딕", "나눔명조", "맑은 고딕", "굴림", "바탕"]

    def __init__(self, parent, tag: str, rule: dict, engine: HwpEngine, on_save_callback):
        super().__init__(parent)
        self.tag = tag
        self.rule = dict(rule)
        self.engine = engine
        self.on_save_callback = on_save_callback

        self.title(f"태그 서식 편집 - [{tag}]")
        self.geometry("420x460")
        self.configure(bg=Colors.CARD_BG)
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self._build_ui()

    def _build_ui(self):
        container = tk.Frame(self, bg=Colors.CARD_BG, padx=20, pady=18)
        container.pack(fill="both", expand=True)

        tk.Label(container, text=f"🏷️ [{self.tag}] 서식 규칙 편집", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(container, text="이 태그에 일괄 적용될 글꼴, 크기, 굵기, 기호, 줄간격을 설정합니다.", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 14))

        # 한글에서 즉시 가져오기 퀵 버튼
        fetch_card = tk.Frame(container, bg="#08172E", padx=12, pady=10, highlightbackground=Colors.BORDER_CYAN, highlightthickness=1)
        fetch_card.pack(fill="x", pady=(0, 14))
        tk.Label(fetch_card, text="💡 한글에서 드래그(블록)한 서식을 가져올까요?", font=Fonts.TINY_BOLD, fg=Colors.TEXT, bg="#08172E").pack(anchor="w")
        SecondaryButton(fetch_card, text="📸 한글 선택 영역 서식 즉시 가져오기", command=self._fetch_from_hwp).pack(fill="x", pady=(6, 0))

        # 폼 필드
        form = tk.Frame(container, bg=Colors.CARD_BG)
        form.pack(fill="x", pady=(0, 16))

        # 1. 머리기호
        tk.Label(form, text="머리기호 (Symbol):", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=0, column=0, sticky="w", pady=6)
        self.var_symbol = tk.StringVar(value=self.rule.get("symbol", ""))
        self.ent_symbol = tk.Entry(form, textvariable=self.var_symbol, font=Fonts.BODY, bg="#0A1120", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=14)
        self.ent_symbol.grid(row=0, column=1, sticky="w", padx=10, pady=6)

        # 2. 글꼴
        tk.Label(form, text="글꼴 (Font):", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=1, column=0, sticky="w", pady=6)
        self.var_font = tk.StringVar(value=self.rule.get("font_name", "휴먼고딕"))
        self.cbo_font = ttk.Combobox(form, textvariable=self.var_font, values=self.FONT_PRESETS, width=16)
        self.cbo_font.grid(row=1, column=1, sticky="w", padx=10, pady=6)

        # 3. 글자 크기 (pt)
        tk.Label(form, text="글자 크기 (pt):", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=2, column=0, sticky="w", pady=6)
        self.var_size = tk.DoubleVar(value=float(self.rule.get("font_size", 12.0)))
        self.spn_size = ttk.Spinbox(form, from_=7.0, to=40.0, increment=0.5, textvariable=self.var_size, width=14)
        self.spn_size.grid(row=2, column=1, sticky="w", padx=10, pady=6)

        # 4. 진하게 (Bold)
        tk.Label(form, text="굵게 (Bold):", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=3, column=0, sticky="w", pady=6)
        self.var_bold = tk.BooleanVar(value=bool(self.rule.get("bold", False)))
        self.chk_bold = tk.Checkbutton(form, text="진하게(Bold) 적용", variable=self.var_bold, font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CARD_BG, selectcolor="#050811", activebackground=Colors.CARD_BG)
        self.chk_bold.grid(row=3, column=1, sticky="w", padx=10, pady=6)

        # 5. 줄간격 (%)
        tk.Label(form, text="줄간격 (%):", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=4, column=0, sticky="w", pady=6)
        self.var_line = tk.IntVar(value=int(self.rule.get("line_spacing", 160)))
        self.spn_line = ttk.Spinbox(form, from_=100, to=250, increment=10, textvariable=self.var_line, width=14)
        self.spn_line.grid(row=4, column=1, sticky="w", padx=10, pady=6)

        # 하단 액션 버튼
        btn_bar = tk.Frame(container, bg=Colors.CARD_BG)
        btn_bar.pack(fill="x", pady=(10, 0))

        GhostButton(btn_bar, text="취소", command=self.destroy).pack(side="left")
        PrimaryButton(btn_bar, text="💾 규칙 저장 및 즉시 반영", command=self._save_rule).pack(side="right")

    def _fetch_from_hwp(self):
        if not self.engine.is_connected():
            messagebox.showwarning("한글 미연결", "한글 프로그램이 연결되어 있지 않습니다.", parent=self)
            return

        hwp = self.engine.hwp
        try:
            # 글자 모양 읽기
            c_act = hwp.CreateAction("CharShape")
            if c_act:
                c_set = c_act.CreateSet()
                c_act.GetDefault(c_set)
                f_name = c_set.Item("FaceNameHangul") or c_set.Item("FaceNameUser")
                if f_name:
                    self.var_font.set(str(f_name))
                h = c_set.Item("Height")
                if h and h > 0:
                    self.var_size.set(round(float(h) / 100.0, 1))
                self.var_bold.set(bool(c_set.Item("Bold")))

            # 문단 모양 읽기
            p_act = hwp.CreateAction("ParagraphShape")
            if p_act:
                p_set = p_act.CreateSet()
                p_act.GetDefault(p_set)
                ls = p_set.Item("LineSpacing")
                if ls and ls > 0:
                    self.var_line.set(int(ls))

            messagebox.showinfo("서식 가져오기 완료", f"한글 선택 영역의 서식을 가져왔습니다!\n• 글꼴: {self.var_font.get()}\n• 크기: {self.var_size.get()}pt\n• 굵게: {'예' if self.var_bold.get() else '아니오'}\n• 줄간격: {self.var_line.get()}%", parent=self)
        except Exception as e:
            messagebox.showwarning("가져오기 실패", f"한글에서 서식을 읽어오지 못했습니다: {e}", parent=self)

    def _save_rule(self):
        self.rule["symbol"] = self.var_symbol.get()
        self.rule["font_name"] = self.var_font.get().strip()
        self.rule["font_size"] = round(self.var_size.get(), 1)
        self.rule["bold"] = self.var_bold.get()
        self.rule["line_spacing"] = self.var_line.get()

        if self.on_save_callback:
            self.on_save_callback(self.tag, self.rule)
        self.destroy()


class OfficialDocDialog(tk.Toplevel):
    """국가 표준 공문서(기안문/시행문) 자동 생성 설정 대화상자"""

    def __init__(self, master, engine: HwpEngine):
        super().__init__(master)
        self.engine = engine
        self.title("🏛️ 표준 공문서(기안문/시행문) 1클릭 자동 생성")
        self.geometry("540x660+120+60")
        self.configure(bg=Colors.BG)
        self.attributes("-topmost", True)
        self._build_ui()

    def _build_ui(self):
        container = CardFrame(self, padx=20, pady=16)
        container.pack(fill="both", expand=True, padx=12, pady=12)
        c = container.get_container()

        tk.Label(c, text="🏛️ 표준 공문서(기안문/시행문) 자동 작성", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c, text="교육청 및 학교 표준 규격(상단 슬로건, 제목, 개조식 본문, 결재선, 시행정보)으로 자동 생성합니다.", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 10))

        # 입력 폼
        form = tk.Frame(c, bg=Colors.CARD_BG)
        form.pack(fill="x", pady=4)

        # 1. 기관명 & 슬로건
        tk.Label(form, text="발신 기관명:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=0, column=0, sticky="w", pady=4)
        self.ent_org = tk.Entry(form, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=32)
        self.ent_org.insert(0, "경상남도교육청")
        self.ent_org.grid(row=0, column=1, sticky="w", padx=8, pady=4)

        tk.Label(form, text="상단 슬로건:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=1, column=0, sticky="w", pady=4)
        self.ent_slogan = tk.Entry(form, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=32)
        self.ent_slogan.insert(0, "창의적 민주시민을 기르는 혁신미래교육")
        self.ent_slogan.grid(row=1, column=1, sticky="w", padx=8, pady=4)

        # 2. 수신 & 관련
        tk.Label(form, text="수신:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=2, column=0, sticky="w", pady=4)
        self.ent_receiver = tk.Entry(form, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=32)
        self.ent_receiver.insert(0, "수신자 참조 (도내 초·중·고·특수학교장)")
        self.ent_receiver.grid(row=2, column=1, sticky="w", padx=8, pady=4)

        tk.Label(form, text="관련 문서:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=3, column=0, sticky="w", pady=4)
        self.ent_related = tk.Entry(form, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=32)
        self.ent_related.insert(0, "학교정책과-4820(2026. 00. 00.)")
        self.ent_related.grid(row=3, column=1, sticky="w", padx=8, pady=4)

        # 3. 공문 제목
        tk.Label(c, text="공문 제목:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(6, 2))
        self.ent_title = tk.Entry(c, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY)
        self.ent_title.insert(0, "2026학년도 학교 교육혁신 및 에듀테크 수업 활성화 추진 계획 안내")
        self.ent_title.pack(fill="x", pady=(0, 6), ipady=2)

        # 4. 추진 목적 / 취지
        tk.Label(c, text="추진 목적 및 취지 (본문 2번 문장):", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(4, 2))
        self.ent_purpose = tk.Entry(c, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY)
        self.ent_purpose.insert(0, "디지털 기반 맞춤형 학습 지원과 교원의 에듀테크 수업 역량 신장을 위하여 다음과 같이 계획을 추진하오니 기한 내 협조하여 주시기 바랍니다.")
        self.ent_purpose.pack(fill="x", pady=(0, 8), ipady=2)

        # 5. 발신명의 & 담당부서
        row_foot = tk.Frame(c, bg=Colors.CARD_BG)
        row_foot.pack(fill="x", pady=(0, 10))
        tk.Label(row_foot, text="발신명의:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.ent_sender = tk.Entry(row_foot, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=16)
        self.ent_sender.insert(0, "경상남도교육감")
        self.ent_sender.pack(side="left", padx=(6, 14))

        tk.Label(row_foot, text="담당부서:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.ent_dept = tk.Entry(row_foot, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=14)
        self.ent_dept.insert(0, "학교정책과")
        self.ent_dept.pack(side="left", padx=(6, 0))

        # 하단 액션 버튼
        btn_bar = tk.Frame(c, bg=Colors.CARD_BG)
        btn_bar.pack(fill="x", pady=(10, 0))
        GhostButton(btn_bar, text="취소", command=self.destroy).pack(side="left")
        PrimaryButton(btn_bar, text="🚀 한글에 공문서 즉시 생성", command=self._generate_doc).pack(side="right")

    def _generate_doc(self):
        doc_data = {
            "org_name": self.ent_org.get().strip() or "경상남도교육청",
            "slogan": self.ent_slogan.get().strip() or "창의적 민주시민을 기르는 미래교육",
            "receiver": self.ent_receiver.get().strip() or "수신자 참조",
            "related": self.ent_related.get().strip() or "학교정책과-4820",
            "title": self.ent_title.get().strip() or "공문 제목",
            "purpose": self.ent_purpose.get().strip() or "계획을 다음과 같이 추진합니다.",
            "sender_title": self.ent_sender.get().strip() or "경상남도교육감",
            "dept": self.ent_dept.get().strip() or "학교정책과"
        }

        ok = self.engine.create_official_document(doc_data)
        if ok:
            ToastNotification.show(self.master, "국가 표준 공문서가 성공적으로 생성되었습니다!")
            self.destroy()
        else:
            messagebox.showwarning("생성 실패", "한글 프로그램이 연결되어 있지 않거나 생성 중 오류가 발생했습니다.", parent=self)


class HakfficeSlimPanel(tk.Toplevel):
    """한글(HWP) 창 옆에 나란히 띄워두고 사용하는 세로형 슬림 플로팅 툴바 패널"""

    def __init__(self, master, engine: HwpEngine, converter: TagConverter, styler: StyleLearningManager):
        super().__init__(master)
        self.parent_page = master
        self.engine = engine
        self.converter = converter
        self.styler = styler

        self.title("학피스 슬림 툴바")
        self.geometry("280x720+50+50")
        self.configure(bg="#050811")
        self.attributes("-topmost", True)
        self._build_ui()

    def _build_ui(self):
        head = tk.Frame(self, bg="#0C2340", padx=10, pady=8)
        head.pack(fill="x")
        tk.Label(head, text="⚡ 학피스 세로 슬림 패널", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg="#0C2340").pack(side="left")
        GhostButton(head, text="✕", command=self.withdraw).pack(side="right")

        # 스크롤 캔버스
        container = tk.Frame(self, bg="#050811")
        container.pack(fill="both", expand=True, padx=8, pady=8)

        # 1. 메인 일괄 변환
        PrimaryButton(container, text="⚡ 태그 서식 일괄 변환", command=self._do_convert).pack(fill="x", pady=4)
        SecondaryButton(container, text="📝 예시 태그 샘플 생성", command=self._do_sample).pack(fill="x", pady=2)

        # 구분선
        tk.Frame(container, bg=Colors.BORDER, height=1).pack(fill="x", pady=8)

        # 2. 공문서 규격 상자 & 공문서 자동화
        tk.Label(container, text="🏛️ 공문서 규격 상자 & 자동화", font=Fonts.TINY, fg=Colors.PRIMARY, bg="#050811").pack(anchor="w")
        PrimaryButton(container, text="🏛️ 표준 공문서 자동 작성", command=lambda: OfficialDocDialog(self, self.engine)).pack(fill="x", pady=2)
        SecondaryButton(container, text="📦 3줄 규격 제목 박스", command=lambda: self.engine.create_title_box()).pack(fill="x", pady=2)
        SecondaryButton(container, text="🏷️ 소제목 뱃지 (Ⅰ 추진배경)", command=lambda: self.engine.create_header_badge_box("Ⅰ", "추진 배경 및 목적", is_heading=True)).pack(fill="x", pady=2)
        SecondaryButton(container, text="📑 뱃지형 참고 상자", command=lambda: self.engine.create_header_badge_box("참고", "세부 일정 및 예산 집행 계획은 행정실 협조를 통해 확정함", is_heading=False)).pack(fill="x", pady=2)
        SecondaryButton(container, text="📎 뱃지형 붙임 상자", command=lambda: self.engine.create_header_badge_box("붙임", "2026학년도 연간 학사 일정 및 교육과정 편제표 1부", is_heading=False)).pack(fill="x", pady=2)
        SecondaryButton(container, text="📄 1페이지 완성형 표지", command=lambda: self.engine.create_cover_page()).pack(fill="x", pady=2)

        # 구분선
        tk.Frame(container, bg=Colors.BORDER, height=1).pack(fill="x", pady=8)

        # 3. 시험지 특화
        tk.Label(container, text="📝 시험지 특화 도구", font=Fonts.TINY, fg=Colors.PRIMARY, bg="#050811").pack(anchor="w")
        PrimaryButton(container, text="💯 배점 합산 & 상단 표기", command=self._do_score).pack(fill="x", pady=2)
        SecondaryButton(container, text="🔢 문항 번호 순차 재배열", command=self._do_renumber).pack(fill="x", pady=2)

        # 구분선
        tk.Frame(container, bg=Colors.BORDER, height=1).pack(fill="x", pady=8)

        # 4. 서식 학습
        tk.Label(container, text="📸 서식 개인화 (동적 버튼)", font=Fonts.TINY, fg=Colors.PRIMARY, bg="#050811").pack(anchor="w")
        SecondaryButton(container, text="📸 현재 서식 학습 (드래그)", command=self._do_capture_style).pack(fill="x", pady=2)

        # 동적 버튼 프레임
        self.dynamic_btn_frame = tk.Frame(container, bg="#050811")
        self.dynamic_btn_frame.pack(fill="x", pady=4)
        self.refresh_dynamic_buttons()

    def refresh_dynamic_buttons(self):
        for w in self.dynamic_btn_frame.winfo_children():
            w.destroy()
        for preset in self.styler.custom_buttons:
            name = preset.get("name", "서식")
            GhostButton(self.dynamic_btn_frame, text=f"✨ {name}", command=lambda p=preset: self.styler.apply_learned_style(p)).pack(fill="x", pady=1)

    def _do_convert(self):
        count, msg = self.converter.convert_all_tags()
        messagebox.showinfo("학피스 일괄 변환", msg)

    def _do_sample(self):
        ok = self.engine.create_sample_document()
        if ok:
            messagebox.showinfo("샘플 생성", "한글 문서에 테스트용 태그 문서가 자동 생성되었습니다.")
        else:
            messagebox.showwarning("안내", "한글 프로그램이 연결되지 않았습니다.")

    def _do_score(self):
        ok, msg = self.engine.insert_total_score_at_top()
        messagebox.showinfo("배점 합산", msg)

    def _do_renumber(self):
        count, msg = self.engine.renumber_questions()
        messagebox.showinfo("문항 재배열", msg)

    def _do_capture_style(self):
        name = simpledialog.askstring("서식 학습", "생성할 버튼 이름을 입력하세요 (예: 네모, 원, 줄, 제목):")
        if name:
            ok, msg = self.styler.capture_current_style(name.strip(), tag_converter=self.converter)
            messagebox.showinfo("서식 학습", msg)
            if ok:
                self.refresh_dynamic_buttons()
                if hasattr(self.parent_page, "_refresh_rules_tree"):
                    self.parent_page._refresh_rules_tree()


class PageHakffice(tk.Frame):
    """모두의 학피스 메인 탭 뷰"""

    def __init__(self, parent: tk.Widget):
        super().__init__(parent, bg=Colors.BG)
        self.engine = HwpEngine()
        self.converter = TagConverter(self.engine)
        self.styler = StyleLearningManager(self.engine)
        self.slim_panel = None
        self._build_ui()
        # 대시보드 기동 시 자동으로 한글을 띄우지 않고, 사용자가 연결 버튼을 누를 때 실행되도록 설정
        self._update_hwp_status_ui(False)

    def _build_ui(self):
        # ==========================================
        # 상단 HUD 제어 바: 한글 연결 상태 & 퀵 액션
        # ==========================================
        status_bar = tk.Frame(self, bg="#081426", padx=16, pady=10, highlightbackground=Colors.BORDER_CYAN, highlightthickness=1)
        status_bar.pack(fill="x", padx=12, pady=(10, 8))

        self.lbl_hwp_status = tk.Label(status_bar, text="○ 한글 미연결", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT_MUTED, bg="#081426")
        self.lbl_hwp_status.pack(side="left")

        PrimaryButton(status_bar, text="⚡ 한글 연결", command=self._reconnect_hwp).pack(side="left", padx=10)
        SecondaryButton(status_bar, text="📝 샘플 문서", command=self._create_sample_doc).pack(side="left", padx=4)
        SecondaryButton(status_bar, text="🖥️ 슬림 패널", command=self._toggle_slim_panel).pack(side="left", padx=4)
        SecondaryButton(status_bar, text="📋 AI 프롬프트", command=self._copy_ai_prompt).pack(side="right")

        # ==========================================
        # 메인 탭 네비게이션
        # ==========================================
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=12, pady=(0, 10))

        # 탭 1: 서식 일괄 변환 (기본 메인 실행)
        self.tab_convert = tk.Frame(self.notebook, bg=Colors.BG)
        self.notebook.add(self.tab_convert, text=" ⚡ 태그 서식 변환 ")
        self._build_tab_convert()

        # 탭 2: 공문서 서식 도구 모음
        self.tab_box = tk.Frame(self.notebook, bg=Colors.BG)
        self.notebook.add(self.tab_box, text=" 🏛️ 규격 상자 · 표지 ")
        self._build_tab_box()

        # 탭 3: 기안문 및 상장 서식 자동화 (범피스 통합)
        self.tab_bumpice = tk.Frame(self.notebook, bg=Colors.BG)
        self.notebook.add(self.tab_bumpice, text=" 📜 상장 · 공문 서식 ")
        self.bumpice_view = PageHwpAutomation(self.tab_bumpice)
        self.bumpice_view.pack(fill="both", expand=True)

        # 탭 4: 시험지 특화 도구
        self.tab_exam = tk.Frame(self.notebook, bg=Colors.BG)
        self.notebook.add(self.tab_exam, text=" 📝 시험지 도구 ")
        self._build_tab_exam()

        # 탭 5: 서식 개인화 도구 (동적 툴바)
        self.tab_custom = tk.Frame(self.notebook, bg=Colors.BG)
        self.notebook.add(self.tab_custom, text=" 📸 서식 개인화 ")
        self._build_tab_custom()

    # =========================================================================
    # 탭 1: 서식 일괄 변환 (Step 1)
    # =========================================================================
    def _build_tab_convert(self):
        f = self.tab_convert
        panes = tk.PanedWindow(f, orient="horizontal", bg=Colors.BG, sashrelief="flat", bd=0)
        panes.pack(fill="both", expand=True, padx=4, pady=4)

        # 좌측: 변환 실행 및 가이드
        card_run = CardFrame(panes, padx=16, pady=16)
        panes.add(card_run, minsize=460)
        c_r = card_run.get_container()

        tk.Label(c_r, text="🚀 태그 서식 일괄 변환 (원클릭 자동 완성)", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_r, text="문서 내 '제목:', '네모:', '원:', '줄:', '참고:', '붙임:' 태그를 인식하여 규격 상자 및 개조식 기호로 일괄 변환합니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG, wraplength=420, justify="left").pack(anchor="w", pady=(0, 14))

        # 메인 변환 실행 대형 버튼
        PrimaryButton(c_r, text="⚡ 태그 서식 일괄 변환 실행", command=self._action_convert_tags).pack(fill="x", ipady=8, pady=(0, 10))

        # 안내 카드
        guide = tk.Frame(c_r, bg="#08172E", padx=14, pady=12, highlightbackground=Colors.BORDER_CYAN, highlightthickness=1)
        guide.pack(fill="x", pady=(0, 12))
        tk.Label(guide, text="💡 LLM AI 연동 작성 팁:", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg="#08172E").pack(anchor="w")
        tk.Label(
            guide,
            text="1. 우측 상단의 [AI 작성 프롬프트 복사]를 눌러 챗GPT나 제미나이에 붙여넣습니다.\n2. AI가 작성해 준 태그 형식 문안을 한글 프로그램에 붙여넣습니다.\n3. [태그 서식 일괄 변환 실행] 버튼을 누르면 1초 만에 깔끔한 공문서가 완성됩니다!",
            font=Fonts.TINY,
            fg=Colors.TEXT,
            bg="#08172E",
            justify="left"
        ).pack(anchor="w", pady=(4, 0))

        # 변환 로그창
        tk.Label(c_r, text="처리 결과 로그:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(6, 2))
        self.txt_convert_log = tk.Text(c_r, height=8, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1, padx=8, pady=6)
        self.txt_convert_log.pack(fill="both", expand=True)

        # 우측: 태그별 규칙 편집기 (규칙 관리자 & 인라인 직접 수정기)
        card_rule = CardFrame(panes, padx=16, pady=16)
        panes.add(card_rule, minsize=520)
        c_u = card_rule.get_container()

        tk.Label(c_u, text="⚙️ 태그별 서식 규칙 관리자", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_u, text="목록에서 태그를 클릭하면 아래 편집기에서 글꼴, 크기, 기호를 즉시 수정할 수 있습니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 6))

        # 트리뷰 목록
        self.tree_rules = ttk.Treeview(c_u, columns=("tag", "symbol", "font", "size", "line"), show="headings", height=7)
        self.tree_rules.heading("tag", text="태그")
        self.tree_rules.heading("symbol", text="기호")
        self.tree_rules.heading("font", text="글꼴")
        self.tree_rules.heading("size", text="크기")
        self.tree_rules.heading("line", text="줄간격")
        self.tree_rules.column("tag", width=65, anchor="center")
        self.tree_rules.column("symbol", width=55, anchor="center")
        self.tree_rules.column("font", width=110, anchor="w")
        self.tree_rules.column("size", width=65, anchor="center")
        self.tree_rules.column("line", width=75, anchor="center")
        self.tree_rules.pack(fill="x", pady=(0, 8))
        self.tree_rules.bind("<<TreeviewSelect>>", self._on_rule_select)
        self.tree_rules.bind("<Double-1>", lambda event: self._on_rule_select())

        # 인라인 즉시 서식 편집기 패널
        edit_box = tk.Frame(c_u, bg="#0A1120", padx=12, pady=10, highlightbackground=Colors.BORDER_CYAN, highlightthickness=1)
        edit_box.pack(fill="x", pady=(0, 8))

        head_row = tk.Frame(edit_box, bg="#0A1120")
        head_row.pack(fill="x", pady=(0, 6))
        self.lbl_selected_tag = tk.Label(head_row, text="선택된 태그: [네모:]", font=Fonts.BODY_BOLD, fg=Colors.PRIMARY, bg="#0A1120")
        self.lbl_selected_tag.pack(side="left")
        SecondaryButton(head_row, text="📸 한글 서식 가져오기", command=self._fetch_style_to_inline).pack(side="right")

        # 폼 그리드
        grid_f = tk.Frame(edit_box, bg="#0A1120")
        grid_f.pack(fill="x", pady=4)

        # 1행: 머리기호, 글꼴
        tk.Label(grid_f, text="기호:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#0A1120").grid(row=0, column=0, sticky="w", pady=3)
        self.var_inline_sym = tk.StringVar(value="□ ")
        self.ent_inline_sym = tk.Entry(grid_f, textvariable=self.var_inline_sym, font=Fonts.CAPTION, bg="#050811", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=8)
        self.ent_inline_sym.grid(row=0, column=1, sticky="w", padx=(4, 12), pady=3)

        tk.Label(grid_f, text="글꼴:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#0A1120").grid(row=0, column=2, sticky="w", pady=3)
        self.var_inline_font = tk.StringVar(value="휴먼고딕")
        self.cbo_inline_font = ttk.Combobox(grid_f, textvariable=self.var_inline_font, values=["휴먼고딕", "HY헤드라인M", "휴먼명조", "함초롬돋움", "함초롬바탕", "나눔고딕", "나눔명조", "맑은 고딕", "굴림", "바탕"], width=13)
        self.cbo_inline_font.grid(row=0, column=3, sticky="w", padx=(4, 0), pady=3)

        # 2행: 글자크기, 굵게, 줄간격
        tk.Label(grid_f, text="크기(pt):", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#0A1120").grid(row=1, column=0, sticky="w", pady=3)
        self.var_inline_size = tk.DoubleVar(value=13.5)
        self.ent_inline_size = tk.Entry(grid_f, textvariable=self.var_inline_size, font=Fonts.CAPTION, bg="#050811", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=8)
        self.ent_inline_size.grid(row=1, column=1, sticky="w", padx=(4, 12), pady=3)

        self.var_inline_bold = tk.BooleanVar(value=True)
        self.chk_inline_bold = tk.Checkbutton(grid_f, text="굵게(Bold)", variable=self.var_inline_bold, font=Fonts.CAPTION, fg=Colors.TEXT, bg="#0A1120", selectcolor="#050811", activebackground="#0A1120")
        self.chk_inline_bold.grid(row=1, column=2, columnspan=2, sticky="w", padx=(4, 0), pady=3)

        # 3행: 줄간격
        tk.Label(grid_f, text="줄간격(%):", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg="#0A1120").grid(row=2, column=0, sticky="w", pady=3)
        self.var_inline_line = tk.IntVar(value=160)
        self.ent_inline_line = tk.Entry(grid_f, textvariable=self.var_inline_line, font=Fonts.CAPTION, bg="#050811", fg="#FFFFFF", insertbackground=Colors.PRIMARY, width=8)
        self.ent_inline_line.grid(row=2, column=1, sticky="w", padx=(4, 12), pady=3)

        # 인라인 저장 버튼
        PrimaryButton(edit_box, text="💾 선택한 태그 서식 즉시 저장 및 반영", command=self._save_inline_rule).pack(fill="x", pady=(6, 2))

        # 하단 보조 버튼
        btn_rule_row = tk.Frame(c_u, bg=Colors.CARD_BG)
        btn_rule_row.pack(fill="x")
        SecondaryButton(btn_rule_row, text="↺ 표준 기본 규칙으로 복원", command=self._reset_rules).pack(side="left")

        self._refresh_rules_tree()
        # 초기 첫 번째 항목 자동 선택
        first_item = self.tree_rules.get_children()
        if first_item:
            self.tree_rules.selection_set(first_item[0])
            self._on_rule_select()

    def _on_rule_select(self, event=None):
        sel = self.tree_rules.selection()
        if not sel:
            return
        vals = self.tree_rules.item(sel[0], "values")
        if not vals:
            return
        tag = vals[0]
        rule = self.converter.rules.get(tag, {})

        self.lbl_selected_tag.configure(text=f"선택된 태그: [{tag}]")
        self.var_inline_sym.set(rule.get("symbol", ""))
        self.var_inline_font.set(rule.get("font_name", "휴먼고딕"))
        self.var_inline_size.set(float(rule.get("font_size", 12.0)))
        self.var_inline_bold.set(bool(rule.get("bold", False)))
        self.var_inline_line.set(int(rule.get("line_spacing", 160)))

    def _fetch_style_to_inline(self):
        if not self.engine.is_connected():
            messagebox.showwarning("한글 미연결", "한글 프로그램이 연결되어 있지 않습니다.")
            return

        hwp = self.engine.hwp
        try:
            c_act = hwp.CreateAction("CharShape")
            if c_act:
                c_set = c_act.CreateSet()
                c_act.GetDefault(c_set)
                f_name = c_set.Item("FaceNameHangul") or c_set.Item("FaceNameUser")
                if f_name:
                    self.var_inline_font.set(str(f_name))
                h = c_set.Item("Height")
                if h and h > 0:
                    self.var_inline_size.set(round(float(h) / 100.0, 1))
                self.var_inline_bold.set(bool(c_set.Item("Bold")))

            p_act = hwp.CreateAction("ParagraphShape")
            if p_act:
                p_set = p_act.CreateSet()
                p_act.GetDefault(p_set)
                ls = p_set.Item("LineSpacing")
                if ls and ls > 0:
                    self.var_inline_line.set(int(ls))

            ToastNotification.show(self, "한글 드래그 서식을 입력창에 가져왔습니다!")
        except Exception as e:
            messagebox.showwarning("서식 읽기 오류", f"한글에서 서식을 읽지 못했습니다: {e}")

    def _save_inline_rule(self):
        sel = self.tree_rules.selection()
        if not sel:
            messagebox.showinfo("안내", "수정할 태그를 목록에서 먼저 선택하세요.")
            return
        vals = self.tree_rules.item(sel[0], "values")
        if not vals:
            return
        tag = vals[0]

        try:
            sz = float(self.var_inline_size.get())
        except ValueError:
            sz = 12.0

        try:
            ls = int(self.var_inline_line.get())
        except ValueError:
            ls = 160

        new_rule = {
            "symbol": self.var_inline_sym.get(),
            "font_name": self.var_inline_font.get().strip(),
            "font_size": round(sz, 1),
            "bold": self.var_inline_bold.get(),
            "line_spacing": ls,
            "color": self.converter.rules.get(tag, {}).get("color", "#000000"),
            "left_margin": self.converter.rules.get(tag, {}).get("left_margin", 0),
            "indent": self.converter.rules.get(tag, {}).get("indent", 0),
            "spacing": self.converter.rules.get(tag, {}).get("spacing", -5)
        }

        self.converter.rules[tag] = new_rule
        self.converter.save_rules(self.converter.rules)
        self._refresh_rules_tree()

        # 방금 수정한 항목 재선택
        for item in self.tree_rules.get_children():
            if self.tree_rules.item(item, "values")[0] == tag:
                self.tree_rules.selection_set(item)
                break

        ToastNotification.show(self, f"[{tag}] 서식 규칙이 성공적으로 저장되었습니다!")

    def _refresh_rules_tree(self):
        for item in self.tree_rules.get_children():
            self.tree_rules.delete(item)
        for tag, rule in self.converter.rules.items():
            sym = rule.get("symbol", "-")
            font = rule.get("font_name", "휴먼명조")
            bold = " (Bold)" if rule.get("bold") else ""
            sz = f"{rule.get('font_size', 10)}pt{bold}"
            ls = f"{rule.get('line_spacing', 160)}%"
            self.tree_rules.insert("", "end", values=(tag, sym, font, sz, ls))

    def _reset_rules(self):
        self.converter.rules = dict(TagConverter.DEFAULT_RULES)
        self.converter.save_rules(self.converter.rules)
        self._refresh_rules_tree()
        ToastNotification.show(self, "태그 규칙이 표준 기본값으로 초기화되었습니다.")

    def _action_convert_tags(self):
        if not self.engine.is_connected():
            self.lbl_hwp_status.configure(text="⏳ 한글 프로그램 연결 시도 중...", fg=Colors.PRIMARY)
            self.update_idletasks()
            if not self.engine.connect(visible=True):
                self._update_hwp_status_ui(False)
                messagebox.showwarning("한글 미연결", "한글 프로그램이 연결되어 있지 않습니다.\n상단의 [⚡ 한글 문서 연결] 버튼을 먼저 눌러주세요.")
                return
            self._update_hwp_status_ui(True)

        self.txt_convert_log.insert("end", f"[{time.strftime('%H:%M:%S')}] 태그 서식 일괄 변환을 시작합니다...\n")
        self.txt_convert_log.see("end")
        self.update_idletasks()

        count, msg = self.converter.convert_all_tags()
        self.txt_convert_log.insert("end", f"[{time.strftime('%H:%M:%S')}] {msg}\n")
        self.txt_convert_log.see("end")
        if count > 0:
            ToastNotification.show(self, msg)
        else:
            messagebox.showinfo("변환 결과", msg)

    # =========================================================================
    # 탭 2: 공문서 규격 상자 & 서식 도구
    # =========================================================================
    def _build_tab_box(self):
        f = self.tab_box
        panes = tk.PanedWindow(f, orient="horizontal", bg=Colors.BG, sashrelief="flat", bd=0)
        panes.pack(fill="both", expand=True, padx=4, pady=4)

        # 좌측: 규격 상자 & 공문서 자동화
        card_box = CardFrame(panes, padx=16, pady=16)
        panes.add(card_box, minsize=480)
        c_b = card_box.get_container()

        tk.Label(c_b, text="🏛️ 공문서 표준 규격 상자 & 자동 작성", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w")

        # 0. 공문서 작성 자동화 (신규 전용 배너)
        doc_card = tk.Frame(c_b, bg="#08172E", padx=12, pady=10, highlightbackground=Colors.PRIMARY, highlightthickness=1)
        doc_card.pack(fill="x", pady=(8, 10))
        tk.Label(doc_card, text="🏛️ 국가 표준 공문서(기안문/시행문) 원클릭 자동 생성", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg="#08172E").pack(anchor="w")
        tk.Label(doc_card, text="상단 교육슬로건, 발신명의, 개조식 본문, 결재선, 시행정보를 갖춘 공문서를 한 번에 완성합니다.", font=Fonts.TINY, fg=Colors.TEXT, bg="#08172E", wraplength=420, justify="left").pack(anchor="w", pady=(2, 6))
        PrimaryButton(doc_card, text="🚀 공문서(기안문/시행문) 작성 마법사 실행", command=lambda: OfficialDocDialog(self, self.engine)).pack(fill="x")

        # 1. 제목 박스
        tk.Label(c_b, text="1. 3줄 공문서 규격 제목 박스 (상하 슬림 남색 바 + 가운데 정렬):", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(6, 4))
        self.entry_title_box_text = tk.Entry(c_b, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        self.entry_title_box_text.insert(0, "2026학년도 학교 교육활동 운영 계획")
        self.entry_title_box_text.pack(fill="x", pady=(0, 6), ipady=3)
        PrimaryButton(c_b, text="📦 3줄 제목 박스 생성", command=self._action_create_title_box).pack(fill="x", pady=(0, 8))

        # 2. 소제목 & 참고 & 붙임 뱃지 박스
        tk.Label(c_b, text="2. 소제목 및 참고 / 붙임 규격 뱃지 상자 (남색 뱃지 + 선명한 본문):", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(4, 4))
        row_badge = tk.Frame(c_b, bg=Colors.CARD_BG)
        row_badge.pack(fill="x", pady=(0, 4))
        SecondaryButton(row_badge, text="🏷️ 소제목 (Ⅰ 추진배경)", command=lambda: self.engine.create_header_badge_box("Ⅰ", "추진 배경 및 목적", is_heading=True)).pack(side="left", fill="x", expand=True, padx=(0, 4))
        SecondaryButton(row_badge, text="🏷️ 소제목 (Ⅱ 추진내용)", command=lambda: self.engine.create_header_badge_box("Ⅱ", "세부 추진 과제", is_heading=True)).pack(side="right", fill="x", expand=True, padx=(4, 0))

        row_box = tk.Frame(c_b, bg=Colors.CARD_BG)
        row_box.pack(fill="x", pady=(0, 8))
        PrimaryButton(row_box, text="📑 뱃지형 참고 상자 삽입", command=lambda: self._action_create_ref_box("참고")).pack(side="left", fill="x", expand=True, padx=(0, 4))
        PrimaryButton(row_box, text="📎 뱃지형 붙임 상자 삽입", command=lambda: self._action_create_ref_box("붙임")).pack(side="right", fill="x", expand=True, padx=(4, 0))

        # 3. 고품격 표지 제작
        tk.Label(c_b, text="3. 1페이지 고품격 기획서/보고서 표지 생성 (연도·대제목·로고·발행기관):", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(4, 4))
        SecondaryButton(c_b, text="📄 완성형 1페이지 표지 즉시 생성", command=self._action_create_cover).pack(fill="x")

        # 우측: 기타 편집 도구
        card_etc = CardFrame(panes, padx=16, pady=16)
        panes.add(card_etc, minsize=480)
        c_e = card_etc.get_container()

        tk.Label(c_e, text="🛠️ 공문서 표준 편집 보조 도구", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")

        # 머릿말
        tk.Label(c_e, text="오른쪽 상단 머릿말:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(8, 2))
        self.entry_header_text = tk.Entry(c_e, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        self.entry_header_text.insert(0, "창의와 열정으로 함께 성장하는 학교")
        self.entry_header_text.pack(fill="x", pady=(0, 4), ipady=3)
        SecondaryButton(c_e, text="✍️ 머릿말 구문 자동 삽입", command=self._action_insert_header).pack(fill="x", pady=(0, 10))

        # 쪽번호 & 누름틀
        btn_grid = tk.Frame(c_e, bg=Colors.CARD_BG)
        btn_grid.pack(fill="x", pady=(0, 12))
        SecondaryButton(btn_grid, text="🔢 하단 중앙 쪽번호 삽입", command=self._action_insert_page_num).pack(side="left", fill="x", expand=True, padx=(0, 4))
        SecondaryButton(btn_grid, text="🖱️ 입력 안내형 누름틀 생성", command=self._action_insert_clickhere).pack(side="right", fill="x", expand=True, padx=(4, 0))

        # 가정통신문 연동 팁 카드
        home_box = tk.Frame(c_e, bg="#08172E", padx=14, pady=10, highlightbackground=Colors.BORDER_CYAN, highlightthickness=1)
        home_box.pack(fill="x")
        tk.Label(home_box, text="💌 가정통신문 작성 지원:", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg="#08172E").pack(anchor="w")
        tk.Label(home_box, text="표준 가정통신문 서식과 연동하여 교외체험학습, 학부모 상담주간, 방과후 신청 안내문을 즉시 작성할 수 있습니다.", font=Fonts.TINY, fg=Colors.TEXT, bg="#08172E", wraplength=400, justify="left").pack(anchor="w", pady=(4, 6))
        SecondaryButton(home_box, text="📋 가정통신문 AI 프롬프트 복사", command=lambda: self._copy_text(AI_PROMPT_TEMPLATE)).pack(fill="x")

    def _action_create_title_box(self):
        t = self.entry_title_box_text.get().strip() or "2026학년도 학교 교육활동 계획"
        ok = self.engine.create_title_box(t)
        if ok:
            ToastNotification.show(self, "3줄 공문서 규격 제목 박스가 생성되었습니다!")
        else:
            messagebox.showwarning("안내", "한글 프로그램에 연결할 수 없습니다. [한글 재연결]을 누르세요.")

    def _action_create_ref_box(self, label: str):
        ok = self.engine.create_three_column_box(label)
        if ok:
            ToastNotification.show(self, f"3칸 규격 {label} 박스가 생성되었습니다!")
        else:
            messagebox.showwarning("안내", "한글 프로그램에 연결할 수 없습니다.")

    def _action_create_cover(self):
        ok = self.engine.create_cover_page()
        if ok:
            ToastNotification.show(self, "용지 맞춤 공문서 표지가 생성되었습니다!")
        else:
            messagebox.showwarning("안내", "한글 프로그램에 연결할 수 없습니다.")

    def _action_insert_header(self):
        t = self.entry_header_text.get().strip() or "함께 성장하는 학교"
        ok = self.engine.insert_header(t)
        if ok:
            ToastNotification.show(self, "오른쪽 상단 머릿말이 삽입되었습니다.")
        else:
            messagebox.showwarning("안내", "한글 연결을 확인하세요.")

    def _action_insert_page_num(self):
        ok = self.engine.insert_page_number()
        if ok:
            ToastNotification.show(self, "문서 하단 중앙 쪽번호가 설정되었습니다.")
        else:
            messagebox.showwarning("안내", "한글 연결을 확인하세요.")

    def _action_insert_clickhere(self):
        ok = self.engine.insert_clickhere_field("작성내용", "이곳을 클릭하여 내용을 입력하십시오.")
        if ok:
            ToastNotification.show(self, "누름틀 필드가 생성되었습니다.")
        else:
            messagebox.showwarning("안내", "한글 연결을 확인하세요.")

    # =========================================================================
    # 탭 3: 시험지 특화 도구
    # =========================================================================
    def _build_tab_exam(self):
        f = self.tab_exam
        card = CardFrame(f, padx=20, pady=20)
        card.pack(fill="both", expand=True, padx=8, pady=8)
        c = card.get_container()

        tk.Label(c, text="📝 시험지 평가원 규격 자동화 도구", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c, text="문서 전체 문항의 배점을 정밀 계산하여 합계를 표기하고, 꼬인 문항 번호를 순차적으로 자동 정렬합니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 14))

        action_grid = tk.Frame(c, bg=Colors.CARD_BG)
        action_grid.pack(fill="x", pady=(0, 16))

        PrimaryButton(action_grid, text="💯 1. 전체 배점 정밀 계산 및 최상단 표기", command=self._action_calc_score).pack(side="left", fill="x", expand=True, padx=(0, 6), ipady=6)
        SecondaryButton(action_grid, text="🔢 2. 문항 번호(1., 2., 3.) 순차 재배열", command=self._action_renumber_questions).pack(side="right", fill="x", expand=True, padx=(6, 0), ipady=6)

        # 결과 리포트 박스
        tk.Label(c, text="배점 수집 및 번호 정렬 진단 리포트:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(4, 4))
        self.txt_exam_report = tk.Text(c, height=12, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1, padx=10, pady=8)
        self.txt_exam_report.pack(fill="both", expand=True)

    def _action_calc_score(self):
        ok, msg = self.engine.insert_total_score_at_top()
        self.txt_exam_report.insert("end", f"[{time.strftime('%H:%M:%S')}] {msg}\n")
        self.txt_exam_report.see("end")
        if ok:
            ToastNotification.show(self, msg)
        else:
            messagebox.showinfo("배점 계산 결과", msg)

    def _action_renumber_questions(self):
        count, msg = self.engine.renumber_questions()
        self.txt_exam_report.insert("end", f"[{time.strftime('%H:%M:%S')}] {msg}\n")
        self.txt_exam_report.see("end")
        ToastNotification.show(self, msg)

    # =========================================================================
    # 탭 4: 서식 개인화 (동적 버튼)
    # =========================================================================
    def _build_tab_custom(self):
        f = self.tab_custom
        card = CardFrame(f, padx=20, pady=20)
        card.pack(fill="both", expand=True, padx=8, pady=8)
        c = card.get_container()

        tk.Label(c, text="📸 서식 개인화 및 표 모양 원클릭 복사 (동적 툴바)", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c, text="한글 문서에서 원하는 글자나 표를 드래그(블록 지정)한 후 [현재 서식 학습]을 누르면 전용 버튼이 생성되어 언제든 동일하게 재현합니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG, wraplength=600, justify="left").pack(anchor="w", pady=(0, 14))

        PrimaryButton(c, text="📸 현재 선택 영역 서식 학습 및 새 버튼 생성", command=self._action_capture_style).pack(anchor="w", pady=(0, 14))

        tk.Label(c, text="학습된 사용자 맞춤 서식 버튼 목록:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(4, 6))

        self.custom_btn_container = tk.Frame(c, bg=Colors.CARD_BG)
        self.custom_btn_container.pack(fill="x", pady=(0, 10))

        self._refresh_custom_buttons()

    def _refresh_custom_buttons(self):
        for w in self.custom_btn_container.winfo_children():
            w.destroy()

        if not self.styler.custom_buttons:
            tk.Label(self.custom_btn_container, text="등록된 맞춤 서식이 없습니다. 한글에서 블록 지정 후 [현재 서식 학습]을 눌러보세요.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w")
            return

        for idx, preset in enumerate(self.styler.custom_buttons):
            row = tk.Frame(self.custom_btn_container, bg=Colors.CHIP_BG, padx=10, pady=6, relief="solid", bd=1)
            row.pack(fill="x", pady=2)
            name = preset.get("name", f"서식_{idx+1}")
            info = f"{preset.get('font_name', '')} {preset.get('font_size', '')}pt (줄간격 {preset.get('line_spacing', '')}%)"

            tk.Label(row, text=f"✨ {name}", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg=Colors.CHIP_BG).pack(side="left")
            tk.Label(row, text=f"({info})", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CHIP_BG).pack(side="left", padx=8)

            GhostButton(row, text="🗑 삭제", command=lambda i=idx: self._delete_custom_button(i)).pack(side="right")
            SecondaryButton(row, text="▶ 현재 커서에 적용", command=lambda p=preset: self.styler.apply_learned_style(p)).pack(side="right", padx=6)

    def _action_capture_style(self):
        name = simpledialog.askstring("서식 학습", "생성할 버튼의 명칭을 입력하세요 (예: 네모, 원, 줄, 제목 등):")
        if not name:
            return
        ok, msg = self.styler.capture_current_style(name.strip(), tag_converter=self.converter)
        if ok:
            ToastNotification.show(self, msg)
            self._refresh_custom_buttons()
            self._refresh_rules_tree()
            if self.slim_panel and self.slim_panel.winfo_exists():
                self.slim_panel.refresh_dynamic_buttons()
        else:
            messagebox.showwarning("서식 학습 안내", msg)

    def _delete_custom_button(self, idx: int):
        if 0 <= idx < len(self.styler.custom_buttons):
            self.styler.custom_buttons.pop(idx)
            self.styler.save_buttons()
            self._refresh_custom_buttons()
            ToastNotification.show(self, "서식 버튼이 삭제되었습니다.")

    # =========================================================================
    # 상단 공통 핸들러
    # =========================================================================
    def _auto_connect_hwp(self):
        ok = self.engine.connect(visible=True)
        self._update_hwp_status_ui(ok)

    def _reconnect_hwp(self):
        self.lbl_hwp_status.configure(text="⏳ 한글 프로그램 연결 및 실행 중...", fg=Colors.PRIMARY)
        self.update_idletasks()
        ok = self.engine.reconnect()
        self._update_hwp_status_ui(ok)
        if ok:
            ToastNotification.show(self, "한글(HWP) 프로그램에 성공적으로 연결되었습니다!")
        else:
            messagebox.showwarning("한글 연결 안내", "한글 프로그램을 실행하거나 연결하지 못했습니다.\n한글(HWP)이 컴퓨터에 설치되어 있는지 확인해 주세요.")

    def _update_hwp_status_ui(self, ok: bool):
        if ok:
            self.lbl_hwp_status.configure(text="● 한글 연결됨", fg=Colors.SUCCESS)
        else:
            self.lbl_hwp_status.configure(text="○ 한글 미연결", fg=Colors.TEXT_MUTED)

    def _create_sample_doc(self):
        ok = self.engine.create_sample_document()
        if ok:
            ToastNotification.show(self, "한글 문서에 테스트용 태그 문서가 자동 생성되었습니다.")
        else:
            messagebox.showwarning("안내", "한글 프로그램을 먼저 실행하고 [한글 재연결]을 누르세요.")

    def _toggle_slim_panel(self):
        if self.slim_panel is None or not self.slim_panel.winfo_exists():
            self.slim_panel = HakfficeSlimPanel(self, self.engine, self.converter, self.styler)
        else:
            self.slim_panel.deiconify()
            self.slim_panel.lift()

    def _copy_ai_prompt(self):
        self._copy_text(AI_PROMPT_TEMPLATE)
        ToastNotification.show(self, "AI 기획안 작성용 프롬프트가 클립보드에 복사되었습니다!")

    def _copy_text(self, txt: str):
        self.clipboard_clear()
        self.clipboard_append(txt)
