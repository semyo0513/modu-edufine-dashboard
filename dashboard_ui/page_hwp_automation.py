# -*- coding: utf-8 -*-
"""모두의 대시보드 - 한글 서식 자동화 & 범피스(Bumpice) 뷰 (page_hwp_automation.py)
엑셀 명렬표와 한글(HWP/HWPX) 서식을 연동하여 상장, 위촉장, 통지표,
개별 안내장을 원클릭으로 일괄 자동 생성 및 HWP/PDF 변환하는 스마트 시스템
"""
import os
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Dict, Any, List

from .design_tokens import Colors, Fonts, Spacing
from .components import CardFrame, PrimaryButton, SecondaryButton, GhostButton, ToastNotification
from dashboard_core.hwp_automation_engine import HwpAutomationEngine


class PageHwpAutomation(tk.Frame):
    """한글 서식 자동화 (범피스) 메인 뷰"""

    def __init__(self, parent: tk.Widget):
        super().__init__(parent, bg=Colors.BG)
        self.engine = HwpAutomationEngine()
        self.output_directory = os.path.join(os.path.expanduser("~"), "Desktop", "모두의_한글문서_출력")
        self._build_ui()

    def _build_ui(self):
        panes = tk.PanedWindow(self, orient="horizontal", bg=Colors.BG, sashrelief="flat", bd=0)
        panes.pack(fill="both", expand=True)

        # ==========================================
        # 좌측 패널: 엑셀 명렬표 데이터 관리
        # ==========================================
        card_excel = CardFrame(panes, padx=16, pady=16)
        panes.add(card_excel, minsize=460)
        c_e = card_excel.get_container()

        tk.Label(c_e, text="📊 1단계: 엑셀 명렬표 데이터 로드", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_e, text="학생 성명, 학번, 생년월일, 수상명 등이 포함된 엑셀 파일을 불러옵니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 10))

        btn_row = tk.Frame(c_e, bg=Colors.CARD_BG)
        btn_row.pack(fill="x", pady=(0, 8))
        PrimaryButton(btn_row, text="📂 엑셀 파일 열기 (.xlsx)", command=self._load_excel_file).pack(side="left", padx=(0, 6))
        SecondaryButton(btn_row, text="💡 샘플 명렬표 생성", command=self._load_sample_data).pack(side="left")

        # 명렬표 요약 배지
        self.lbl_excel_summary = tk.Label(
            c_e,
            text="로드된 명렬표 없음 | 엑셀 파일을 불러오세요.",
            font=Fonts.CAPTION_BOLD,
            fg=Colors.TEXT_MUTED,
            bg=Colors.CHIP_BG,
            padx=12,
            pady=8,
            anchor="w"
        )
        self.lbl_excel_summary.pack(fill="x", pady=(0, 8))

        # 엑셀 데이터 미리보기 트리뷰
        self.tree_excel = ttk.Treeview(c_e, show="headings", height=14)
        self.tree_excel.pack(fill="both", expand=True, pady=(0, 8))

        # ==========================================
        # 우측 패널: 한글 서식 템플릿 & 범피스 실행 제어
        # ==========================================
        card_ctrl = CardFrame(panes, padx=16, pady=16)
        panes.add(card_ctrl, minsize=520)
        c_c = card_ctrl.get_container()

        tk.Label(c_c, text="🖋️ 2단계: 한글 템플릿 서식 (.hwp / .hwpx)", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_c, text="내용이 채워질 기준 양식 파일(상장, 위촉장 등)을 지정합니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 10))

        # 서식 파일 선택 상자
        box_tpl = tk.Frame(c_c, bg=Colors.CHIP_BG, padx=12, pady=10, relief="solid", bd=1)
        box_tpl.pack(fill="x", pady=(0, 12))

        tpl_row = tk.Frame(box_tpl, bg=Colors.CHIP_BG)
        tpl_row.pack(fill="x")
        self.lbl_tpl_path = tk.Label(tpl_row, text="선택된 한글 서식이 없습니다.", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT_MUTED, bg=Colors.CHIP_BG, anchor="w")
        self.lbl_tpl_path.pack(side="left", fill="x", expand=True)
        SecondaryButton(tpl_row, text="📑 서식 찾기...", command=self._select_template_file).pack(side="right")

        # 치환 가이드 팁
        guide_box = tk.Frame(c_c, bg="#081A2E", padx=12, pady=8, highlightbackground=Colors.BORDER_CYAN, highlightthickness=1)
        guide_box.pack(fill="x", pady=(0, 14))
        tk.Label(guide_box, text="💡 범피스 치환 문법 안내:", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg="#081A2E").pack(anchor="w")
        tk.Label(
            guide_box,
            text="• 한글 본문 안에 {{이름}}, {{학번}}, {{상장명}}, {{날짜}} 처럼 중괄호 2개로 적어두면 엑셀 열 데이터로 자동 치환됩니다.\n• 또는 한글 공식 '누름틀/필드' 이름을 엑셀 열 이름과 같게 만드셔도 100% 자동 연동됩니다.",
            font=Fonts.TINY,
            fg=Colors.TEXT,
            bg="#081A2E",
            justify="left"
        ).pack(anchor="w", pady=(2, 0))

        # 3단계 옵션 설정
        tk.Label(c_c, text="⚙️ 3단계: 출력 파일명 및 변환 옵션", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 8))

        opt_grid = tk.Frame(c_c, bg=Colors.CARD_BG)
        opt_grid.pack(fill="x", pady=(0, 12))

        tk.Label(opt_grid, text="개별 파일명 서식:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).grid(row=0, column=0, sticky="w", pady=4)
        self.entry_fname_pattern = tk.Entry(opt_grid, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1, width=32)
        self.entry_fname_pattern.insert(0, "{번호}_{이름}_{서식명}")
        self.entry_fname_pattern.grid(row=0, column=1, sticky="w", padx=8, pady=4, ipady=3)

        self.var_pdf_convert = tk.BooleanVar(value=False)
        tk.Checkbutton(
            opt_grid,
            text="PDF 파일도 함께 일괄 변환 저장 (한글 COM 연동)",
            variable=self.var_pdf_convert,
            font=Fonts.CAPTION,
            fg=Colors.TEXT,
            bg=Colors.CARD_BG,
            selectcolor="#070D1A",
            activebackground=Colors.CARD_BG,
            activeforeground="#00F0FF"
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=4)

        # 실행 버튼
        btn_action_row = tk.Frame(c_c, bg=Colors.CARD_BG)
        btn_action_row.pack(fill="x", pady=(4, 12))

        self.btn_start = PrimaryButton(btn_action_row, text="🚀 모두의 범피스: 한글 서식 일괄 자동 생성 시작", command=self._start_generation)
        self.btn_start.pack(side="left", fill="x", expand=True, padx=(0, 6))

        SecondaryButton(btn_action_row, text="📂 결과 폴더 열기", command=self._open_output_dir).pack(side="right")

        # 진행률 및 실시간 상태
        stat_box = tk.Frame(c_c, bg=Colors.CHIP_BG, padx=14, pady=10)
        stat_box.pack(fill="x")

        self.lbl_progress = tk.Label(stat_box, text="대기 중 - 엑셀 명렬표와 한글 서식을 지정 후 시작하세요.", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CHIP_BG)
        self.lbl_progress.pack(anchor="w", pady=(0, 4))

        self.progress_bar = ttk.Progressbar(stat_box, orient="horizontal", mode="determinate")
        self.progress_bar.pack(fill="x", pady=(0, 4))

        self.lbl_detail = tk.Label(stat_box, text="저장 위치: " + self.output_directory, font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CHIP_BG)
        self.lbl_detail.pack(anchor="w")

    # -------------------------------------------------------------
    # 이벤트 핸들러
    # -------------------------------------------------------------
    def _load_excel_file(self):
        f = filedialog.askopenfilename(
            title="엑셀 명렬표 파일 선택",
            filetypes=[("엑셀 파일", "*.xlsx *.xls"), ("모든 파일", "*.*")]
        )
        if not f:
            return

        try:
            cols, data = self.engine.load_excel_data(f)
            self._render_excel_table(cols, data)
            self.lbl_excel_summary.configure(
                text=f"✅ 로드됨: {os.path.basename(f)} (총 {len(data)}명 · 열 {len(cols)}개)",
                fg=Colors.PRIMARY
            )
            ToastNotification.show(self, f"명렬표 {len(data)}명의 데이터를 불러왔습니다.")
        except Exception as e:
            messagebox.showerror("오류", f"엑셀 파일을 읽는 중 오류가 발생했습니다: {e}")

    def _load_sample_data(self):
        """테스트용 상장 수여 샘플 데이터 생성"""
        cols = ["번호", "이름", "생년월일", "상장명", "수상부문", "수여일자"]
        sample_rows = [
            {"번호": "1", "이름": "김민수", "생년월일": "2009.03.15", "상장명": "모범상", "수상부문": "학습부문", "수여일자": "2026. 12. 24."},
            {"번호": "2", "이름": "이하은", "생년월일": "2009.07.22", "상장명": "선행상", "수상부문": "봉사부문", "수여일자": "2026. 12. 24."},
            {"번호": "3", "이름": "박준호", "생년월일": "2009.11.05", "상장명": "창의상", "수상부문": "과학탐구", "수여일자": "2026. 12. 24."},
            {"번호": "4", "이름": "최수아", "생년월일": "2009.01.30", "상장명": "모범상", "수상부문": "학습부문", "수여일자": "2026. 12. 24."},
            {"번호": "5", "이름": "정우진", "생년월일": "2009.09.18", "상장명": "체육상", "수상부문": "육상종목", "수여일자": "2026. 12. 24."},
        ]
        self.engine.excel_columns = cols
        self.engine.excel_data = sample_rows
        self._render_excel_table(cols, sample_rows)
        self.lbl_excel_summary.configure(
            text="✅ 샘플 명렬표 (학생 5명 · 상장 수여 예시) 로드 완료",
            fg=Colors.PRIMARY
        )
        ToastNotification.show(self, "샘플 학생 5명의 명렬표를 불러왔습니다.")

    def _render_excel_table(self, cols: List[str], data: List[Dict[str, Any]]):
        self.tree_excel["columns"] = cols
        for c in cols:
            self.tree_excel.heading(c, text=c)
            self.tree_excel.column(c, width=100, anchor="center")

        for item in self.tree_excel.get_children():
            self.tree_excel.delete(item)

        for row in data:
            vals = [row.get(c, "") for c in cols]
            self.tree_excel.insert("", "end", values=vals)

    def _select_template_file(self):
        f = filedialog.askopenfilename(
            title="한글 서식 템플릿 선택",
            filetypes=[("한글 서식 파일", "*.hwpx *.hwp"), ("모든 파일", "*.*")]
        )
        if not f:
            return

        self.engine.set_template(f)
        self.lbl_tpl_path.configure(text=f"✅ 선택됨: {os.path.basename(f)}", fg=Colors.PRIMARY)
        ToastNotification.show(self, f"한글 템플릿 '{os.path.basename(f)}'이 설정되었습니다.")

    def _start_generation(self):
        if self.engine.is_running:
            return

        if not self.engine.excel_data:
            messagebox.showwarning("안내", "먼저 엑셀 명렬표 데이터를 불러오세요.")
            return

        if not self.engine.template_path or not os.path.exists(self.engine.template_path):
            messagebox.showwarning("안내", "먼저 한글 서식 파일(.hwp 또는 .hwpx)을 선택하세요.")
            return

        pattern = self.entry_fname_pattern.get().strip() or "{번호}_{이름}_{서식명}"
        pdf_conv = self.var_pdf_convert.get()

        self.btn_start.configure(state="disabled")
        self.progress_bar["maximum"] = len(self.engine.excel_data)
        self.progress_bar["value"] = 0
        self.lbl_progress.configure(text="🚀 한글 문서 대량 생성 시작...", fg=Colors.PRIMARY)

        def _on_progress(cur, total, preview):
            self.after(0, lambda: self._update_progress(cur, total, preview))

        def _on_finish(success, msg, files):
            self.after(0, lambda: self._update_finish(success, msg, files))

        self.engine.run_batch_generation(
            output_dir=self.output_directory,
            filename_pattern=pattern,
            convert_to_pdf=pdf_conv,
            on_progress=_on_progress,
            on_finish=_on_finish
        )

    def _update_progress(self, cur: int, total: int, preview: str):
        pct = int((cur / total) * 100) if total > 0 else 0
        self.progress_bar["value"] = cur
        self.lbl_progress.configure(text=f"⏳ 문서 생성 중: {cur}/{total} ({pct}%) | {preview}")

    def _update_finish(self, success: bool, msg: str, files: List[str]):
        self.btn_start.configure(state="normal")
        if success:
            self.lbl_progress.configure(text=f"🎉 {msg}", fg=Colors.SUCCESS)
            ToastNotification.show(self, msg)
            if messagebox.askyesno("완료", f"{msg}\n생성된 폴더를 바로 여시겠습니까?"):
                self._open_output_dir()
        else:
            self.lbl_progress.configure(text=f"⚠️ {msg}", fg=Colors.DANGER)
            messagebox.showerror("오류", msg)

    def _open_output_dir(self):
        os.makedirs(self.output_directory, exist_ok=True)
        try:
            os.startfile(self.output_directory)
        except Exception:
            subprocess.Popen(["explorer", self.output_directory])
