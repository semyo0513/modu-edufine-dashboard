# -*- coding: utf-8 -*-
"""모두의 대시보드 - 스마트 PDF 종합 툴킷 UI (page_pdf_toolkit.py)
PDF 병합, 분할, 페이지 추출/회전, 고해상도 이미지 변환, 보안 관리
"""
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import List

from .design_tokens import Colors, Fonts, Spacing
from .components import CardFrame, PrimaryButton, SecondaryButton, GhostButton, ToastNotification
from dashboard_core.pdf_toolkit_engine import PdfToolkitEngine


class PagePdfToolkit(tk.Frame):
    """스마트 PDF 툴킷 뷰"""

    def __init__(self, parent: tk.Widget):
        super().__init__(parent, bg=Colors.BG)
        self.file_list: List[str] = []
        self._build_ui()

    def _build_ui(self):
        panes = tk.PanedWindow(self, orient="horizontal", bg=Colors.BG, sashrelief="flat", bd=0)
        panes.pack(fill="both", expand=True)

        # ==========================================
        # 좌측 패널: PDF 파일 목록 및 관리
        # ==========================================
        card_files = CardFrame(panes, padx=16, pady=16)
        panes.add(card_files, minsize=460)
        c_f = card_files.get_container()

        tk.Label(c_f, text="📑 대상 PDF 파일 목록", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_f, text="작업할 PDF 파일들을 추가하고 순서를 정렬하세요.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 10))

        # 버튼 행
        btn_row = tk.Frame(c_f, bg=Colors.CARD_BG)
        btn_row.pack(fill="x", pady=(0, 8))

        PrimaryButton(btn_row, text="➕ PDF 파일 추가", command=self._add_files).pack(side="left", padx=(0, 6))
        SecondaryButton(btn_row, text="▲ 위로", command=lambda: self._move_item(-1)).pack(side="left", padx=2)
        SecondaryButton(btn_row, text="▼ 아래로", command=lambda: self._move_item(1)).pack(side="left", padx=2)
        GhostButton(btn_row, text="🗑 비우기", command=self._clear_files).pack(side="right")

        # 파일 트리뷰
        self.tree_files = ttk.Treeview(c_f, columns=("idx", "name", "pages", "size"), show="headings", height=14)
        self.tree_files.heading("idx", text="순서")
        self.tree_files.heading("name", text="파일명")
        self.tree_files.heading("pages", text="페이지")
        self.tree_files.heading("size", text="용량")
        self.tree_files.column("idx", width=45, anchor="center")
        self.tree_files.column("name", width=220, anchor="w")
        self.tree_files.column("pages", width=65, anchor="center")
        self.tree_files.column("size", width=75, anchor="e")
        self.tree_files.pack(fill="both", expand=True, pady=(0, 8))
        self.tree_files.bind("<Delete>", lambda e: self._remove_selected())

        # 요약 배지
        self.lbl_summary = tk.Label(
            c_f,
            text="등록된 파일: 0개 | 총 페이지: 0장",
            font=Fonts.CAPTION_BOLD,
            fg=Colors.PRIMARY,
            bg=Colors.CHIP_BG,
            padx=12,
            pady=8,
            anchor="w"
        )
        self.lbl_summary.pack(fill="x")

        # ==========================================
        # 우측 패널: 고도화 PDF 도구 탭
        # ==========================================
        card_tools = CardFrame(panes, padx=16, pady=16)
        panes.add(card_tools, minsize=520)
        c_t = card_tools.get_container()

        tk.Label(c_t, text="🛠️ PDF 고도화 기능 제어 센터", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w")
        tk.Label(c_t, text="병합, 분할, 회전, 고해상도 이미지 변환 및 보안 암호 설정을 수행합니다.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 10))

        # 세그먼트 도구 선택 탭
        self.tool_notebook = ttk.Notebook(c_t)
        self.tool_notebook.pack(fill="both", expand=True, pady=(0, 10))

        # 탭 1: 병합 (Merge)
        self.tab_merge = tk.Frame(self.tool_notebook, bg=Colors.CARD_BG, padx=12, pady=12)
        self.tool_notebook.add(self.tab_merge, text=" 🔗 병합 ")
        self._build_tab_merge()

        # 탭 2: 분할 & 추출 (Split & Extract)
        self.tab_split = tk.Frame(self.tool_notebook, bg=Colors.CARD_BG, padx=12, pady=12)
        self.tool_notebook.add(self.tab_split, text=" ✂️ 분할 · 추출 ")
        self._build_tab_split()

        # 탭 3: 회전 및 정리 (Rotate)
        self.tab_rotate = tk.Frame(self.tool_notebook, bg=Colors.CARD_BG, padx=12, pady=12)
        self.tool_notebook.add(self.tab_rotate, text=" 🔄 회전 · 정리 ")
        self._build_tab_rotate()

        # 탭 4: 이미지 변환 (PDF to Images)
        self.tab_img = tk.Frame(self.tool_notebook, bg=Colors.CARD_BG, padx=12, pady=12)
        self.tool_notebook.add(self.tab_img, text=" 🖼️ 이미지 변환 ")
        self._build_tab_img()

        # 탭 5: 보안 및 텍스트 추출 (Security & Text)
        self.tab_sec = tk.Frame(self.tool_notebook, bg=Colors.CARD_BG, padx=12, pady=12)
        self.tool_notebook.add(self.tab_sec, text=" 🔒 보안 · 텍스트 ")
        self._build_tab_sec()

        # 탭 6: PDF 압축 최적화 (용량 줄이기)
        self.tab_compress = tk.Frame(self.tool_notebook, bg=Colors.CARD_BG, padx=12, pady=12)
        self.tool_notebook.add(self.tab_compress, text=" 🗜️ 용량 압축 ")
        self._build_tab_compress()

        # 실시간 상태 표시줄
        self.lbl_status = tk.Label(c_t, text="준비 완료 - 수행할 PDF 작업을 선택하세요.", font=Fonts.CAPTION, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG, anchor="w")
        self.lbl_status.pack(fill="x")

    # -------------------------------------------------------------
    # 탭별 세부 구현
    # -------------------------------------------------------------
    def _build_tab_merge(self):
        f = self.tab_merge
        tk.Label(f, text="여러 PDF 파일을 좌측 목록 순서대로 하나로 합칩니다.", font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 10))

        info_box = tk.Frame(f, bg=Colors.CHIP_BG, padx=14, pady=10, relief="solid", bd=1)
        info_box.pack(fill="x", pady=(0, 14))
        tk.Label(info_box, text="💡 팁: 학교 가정통신문, 결재 공문 증빙서류, 학급 문집 등을 하나로 묶을 때 편리합니다.", font=Fonts.TINY, fg=Colors.PRIMARY, bg=Colors.CHIP_BG).pack(anchor="w")

        PrimaryButton(f, text="🚀 PDF 파일 하나로 결합하기", command=self._action_merge).pack(fill="x", ipady=4)

    def _build_tab_split(self):
        f = self.tab_split
        tk.Label(f, text="선택한 PDF 파일에서 원하는 페이지만 골라내거나 낱장 분할합니다.", font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 8))

        row1 = tk.Frame(f, bg=Colors.CARD_BG)
        row1.pack(fill="x", pady=(0, 10))
        tk.Label(row1, text="추출할 페이지 범위:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.entry_split_range = tk.Entry(row1, width=20, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        self.entry_split_range.insert(0, "1-3, 5")
        self.entry_split_range.pack(side="left", padx=8, ipady=3)
        tk.Label(row1, text="(예: 1-3, 5 / 비워두면 1장씩 분할)", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(side="left")

        PrimaryButton(f, text="✂️ 지정 페이지 범위만 새 PDF로 추출", command=self._action_extract_range).pack(fill="x", pady=(0, 8))
        SecondaryButton(f, text="📑 1페이지씩 낱장 파일로 일괄 분할", command=self._action_split_all).pack(fill="x")

    def _build_tab_rotate(self):
        f = self.tab_rotate
        tk.Label(f, text="스캔 문서나 잘못 회전된 PDF 페이지를 바로잡습니다.", font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 8))

        row_deg = tk.Frame(f, bg=Colors.CARD_BG)
        row_deg.pack(fill="x", pady=(0, 10))
        tk.Label(row_deg, text="회전 각도:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.var_rotate_deg = tk.IntVar(value=90)
        for deg in [90, 180, 270]:
            tk.Radiobutton(
                row_deg, text=f"시계방향 {deg}°", value=deg, variable=self.var_rotate_deg,
                font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CARD_BG, selectcolor="#070D1A", activebackground=Colors.CARD_BG
            ).pack(side="left", padx=8)

        row_p = tk.Frame(f, bg=Colors.CARD_BG)
        row_p.pack(fill="x", pady=(0, 12))
        tk.Label(row_p, text="대상 페이지:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.entry_rotate_range = tk.Entry(row_p, width=16, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        self.entry_rotate_range.pack(side="left", padx=8, ipady=3)
        tk.Label(row_p, text="(비워두면 전체 페이지 회전)", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.CARD_BG).pack(side="left")

        PrimaryButton(f, text="🔄 회전 적용 및 새 PDF 저장", command=self._action_rotate).pack(fill="x")

    def _build_tab_img(self):
        f = self.tab_img
        tk.Label(f, text="PDF 문서를 깨끗한 고해상도 PNG/JPG 이미지로 렌더링합니다.", font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 8))

        row_opt = tk.Frame(f, bg=Colors.CARD_BG)
        row_opt.pack(fill="x", pady=(0, 10))
        tk.Label(row_opt, text="해상도(DPI):", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.combo_dpi = ttk.Combobox(row_opt, values=["150 (일반)", "200 (선명 - 추천)", "300 (초고화질/인쇄용)"], width=18, state="readonly")
        self.combo_dpi.current(1)
        self.combo_dpi.pack(side="left", padx=(6, 16))

        tk.Label(row_opt, text="포맷:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.combo_fmt = ttk.Combobox(row_opt, values=["PNG (무손실 투명)", "JPG (고압축)"], width=16, state="readonly")
        self.combo_fmt.current(0)
        self.combo_fmt.pack(side="left", padx=6)

        PrimaryButton(f, text="🖼️ PDF 전체 페이지 이미지로 일괄 변환", command=self._action_pdf_to_images).pack(fill="x")

    def _build_tab_sec(self):
        f = self.tab_sec
        tk.Label(f, text="문서 열기 비밀번호를 설정하거나, 기존 암호를 해제합니다.", font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 6))

        row_pw = tk.Frame(f, bg=Colors.CARD_BG)
        row_pw.pack(fill="x", pady=(0, 10))
        tk.Label(row_pw, text="비밀번호:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(side="left")
        self.entry_sec_pw = tk.Entry(row_pw, show="*", width=20, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1)
        self.entry_sec_pw.pack(side="left", padx=8, ipady=3)

        btn_box = tk.Frame(f, bg=Colors.CARD_BG)
        btn_box.pack(fill="x", pady=(0, 10))
        PrimaryButton(btn_box, text="🔒 암호 설정 (잠금)", command=self._action_protect).pack(side="left", fill="x", expand=True, padx=(0, 4))
        SecondaryButton(btn_box, text="🔓 암호 해제", command=self._action_unlock).pack(side="right", fill="x", expand=True, padx=(4, 0))

        tk.Label(f, text="문서 텍스트 미리보기 (앞 5페이지)", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg=Colors.CARD_BG).pack(anchor="w", pady=(4, 2))
        self.txt_pdf_preview = tk.Text(f, height=6, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, relief="solid", bd=1, padx=8, pady=6, wrap="word")
        self.txt_pdf_preview.pack(fill="both", expand=True, pady=(0, 4))
        SecondaryButton(f, text="📖 선택한 PDF 텍스트 추출 미리보기", command=self._action_extract_text).pack(fill="x")

    # -------------------------------------------------------------
    # 파일 목록 관리 핸들러
    # -------------------------------------------------------------
    def _add_files(self):
        files = filedialog.askopenfilenames(
            title="PDF 파일 선택",
            filetypes=[("PDF 파일", "*.pdf"), ("모든 파일", "*.*")]
        )
        if not files:
            return

        for f in files:
            if f not in self.file_list:
                self.file_list.append(f)

        self._refresh_table()
        ToastNotification.show(self, f"총 {len(files)}개의 PDF 파일이 목록에 추가되었습니다.")

    def _refresh_table(self):
        for item in self.tree_files.get_children():
            self.tree_files.delete(item)

        total_pages = 0
        for idx, fp in enumerate(self.file_list, start=1):
            fname = os.path.basename(fp)
            info = PdfToolkitEngine.get_pdf_info(fp)
            pages = info.get("page_count", 0)
            total_pages += pages
            size_kb = info.get("file_size_kb", 0)
            size_str = f"{size_kb} KB" if size_kb < 1024 else f"{round(size_kb/1024, 2)} MB"
            self.tree_files.insert("", "end", values=(idx, fname, f"{pages}p", size_str))

        self.lbl_summary.configure(text=f"등록된 파일: {len(self.file_list)}개 | 총 페이지: {total_pages}장")

    def _move_item(self, direction: int):
        sel = self.tree_files.selection()
        if not sel:
            return
        idx = self.tree_files.index(sel[0])
        new_idx = idx + direction
        if 0 <= new_idx < len(self.file_list):
            item = self.file_list.pop(idx)
            self.file_list.insert(new_idx, item)
            self._refresh_table()
            children = self.tree_files.get_children()
            if children:
                self.tree_files.selection_set(children[new_idx])

    def _remove_selected(self):
        sel = self.tree_files.selection()
        if not sel:
            return
        idx = self.tree_files.index(sel[0])
        if 0 <= idx < len(self.file_list):
            self.file_list.pop(idx)
            self._refresh_table()

    def _clear_files(self):
        self.file_list.clear()
        self._refresh_table()

    def _get_target_file(self) -> str:
        """현재 선택된 파일 또는 첫 번째 파일 반환"""
        sel = self.tree_files.selection()
        if sel:
            idx = self.tree_files.index(sel[0])
            return self.file_list[idx]
        if self.file_list:
            return self.file_list[0]
        return ""

    # -------------------------------------------------------------
    # 기능 실행 핸들러
    # -------------------------------------------------------------
    def _action_merge(self):
        if len(self.file_list) < 2:
            messagebox.showwarning("안내", "병합하려면 최소 2개 이상의 PDF 파일을 추가하세요.")
            return

        out_path = filedialog.asksaveasfilename(
            title="병합된 PDF 파일 저장",
            defaultextension=".pdf",
            filetypes=[("PDF 파일", "*.pdf")],
            initialfile="병합문서_통합본.pdf"
        )
        if not out_path:
            return

        self.lbl_status.configure(text="⏳ PDF 병합 작업 진행 중...", fg=Colors.PRIMARY)
        self.update_idletasks()

        success = PdfToolkitEngine.merge_pdfs(self.file_list, out_path)
        if success:
            self.lbl_status.configure(text=f"✅ 병합 완료: {os.path.basename(out_path)}", fg=Colors.SUCCESS)
            ToastNotification.show(self, "PDF 병합이 성공적으로 완료되었습니다!")
        else:
            self.lbl_status.configure(text="❌ PDF 병합 중 오류가 발생했습니다.", fg=Colors.DANGER)
            messagebox.showerror("오류", "PDF 병합에 실패했습니다.")

    def _action_extract_range(self):
        target = self._get_target_file()
        if not target:
            messagebox.showwarning("안내", "추출할 PDF 파일을 먼저 목록에 추가하세요.")
            return

        range_str = self.entry_split_range.get().strip()
        if not range_str:
            messagebox.showwarning("안내", "추출할 페이지 범위를 입력하세요. (예: 1-3, 5)")
            return

        out_path = filedialog.asksaveasfilename(
            title="추출된 PDF 저장",
            defaultextension=".pdf",
            filetypes=[("PDF 파일", "*.pdf")],
            initialfile=f"{os.path.splitext(os.path.basename(target))[0]}_추출.pdf"
        )
        if not out_path:
            return

        success = PdfToolkitEngine.extract_pages(target, range_str, out_path)
        if success:
            self.lbl_status.configure(text=f"✅ 페이지 추출 완료: {os.path.basename(out_path)}", fg=Colors.SUCCESS)
            ToastNotification.show(self, "지정한 페이지 범위가 새 PDF로 저장되었습니다.")
        else:
            messagebox.showerror("오류", "페이지 추출에 실패했습니다. 페이지 번호를 확인하세요.")

    def _action_split_all(self):
        target = self._get_target_file()
        if not target:
            messagebox.showwarning("안내", "분할할 PDF 파일을 먼저 목록에서 선택하세요.")
            return

        out_dir = filedialog.askdirectory(title="낱장 분할 PDF를 저장할 폴더 선택")
        if not out_dir:
            return

        self.lbl_status.configure(text="⏳ 낱장 분할 진행 중...", fg=Colors.PRIMARY)
        self.update_idletasks()

        files = PdfToolkitEngine.split_pdf_to_pages(target, out_dir)
        self.lbl_status.configure(text=f"✅ 총 {len(files)}장으로 낱장 분할 완료", fg=Colors.SUCCESS)
        ToastNotification.show(self, f"총 {len(files)}개의 낱장 PDF로 분할 저장되었습니다.")

    def _action_rotate(self):
        target = self._get_target_file()
        if not target:
            messagebox.showwarning("안내", "회전할 PDF 파일을 먼저 선택하세요.")
            return

        angle = self.var_rotate_deg.get()
        range_str = self.entry_rotate_range.get().strip()

        out_path = filedialog.asksaveasfilename(
            title="회전된 PDF 저장",
            defaultextension=".pdf",
            filetypes=[("PDF 파일", "*.pdf")],
            initialfile=f"{os.path.splitext(os.path.basename(target))[0]}_회전.pdf"
        )
        if not out_path:
            return

        success = PdfToolkitEngine.rotate_pdf(target, angle, range_str, out_path)
        if success:
            self.lbl_status.configure(text=f"✅ {angle}° 회전 완료: {os.path.basename(out_path)}", fg=Colors.SUCCESS)
            ToastNotification.show(self, f"{angle}° 회전된 새 PDF가 저장되었습니다.")
        else:
            messagebox.showerror("오류", "PDF 회전 작업에 실패했습니다.")

    def _action_pdf_to_images(self):
        target = self._get_target_file()
        if not target:
            messagebox.showwarning("안내", "이미지로 변환할 PDF 파일을 선택하세요.")
            return

        out_dir = filedialog.askdirectory(title="이미지 파일들을 저장할 폴더 선택")
        if not out_dir:
            return

        dpi_vals = [150, 200, 300]
        dpi = dpi_vals[self.combo_dpi.current()]
        fmt = "png" if self.combo_fmt.current() == 0 else "jpg"

        self.lbl_status.configure(text="⏳ 고해상도 이미지 렌더링 중...", fg=Colors.PRIMARY)
        self.update_idletasks()

        imgs = PdfToolkitEngine.pdf_to_images(target, out_dir, dpi=dpi, fmt=fmt)
        if imgs:
            self.lbl_status.configure(text=f"✅ 총 {len(imgs)}장의 고화질 {fmt.upper()} 이미지 생성 완료", fg=Colors.SUCCESS)
            ToastNotification.show(self, f"총 {len(imgs)}장의 이미지가 저장되었습니다.")
        else:
            messagebox.showerror("오류", "이미지 변환 중 오류가 발생했습니다.")

    def _action_protect(self):
        target = self._get_target_file()
        if not target:
            messagebox.showwarning("안내", "암호를 설정할 PDF 파일을 선택하세요.")
            return

        pw = self.entry_sec_pw.get().strip()
        if not pw:
            messagebox.showwarning("안내", "설정할 비밀번호를 입력하세요.")
            return

        out_path = filedialog.asksaveasfilename(
            title="암호화된 PDF 저장",
            defaultextension=".pdf",
            filetypes=[("PDF 파일", "*.pdf")],
            initialfile=f"{os.path.splitext(os.path.basename(target))[0]}_보안.pdf"
        )
        if not out_path:
            return

        success = PdfToolkitEngine.protect_pdf(target, pw, out_path)
        if success:
            self.lbl_status.configure(text="🔒 비밀번호 암호화 저장 완료", fg=Colors.SUCCESS)
            ToastNotification.show(self, "PDF에 열기 비밀번호가 안전하게 설정되었습니다.")
        else:
            messagebox.showerror("오류", "암호 설정에 실패했습니다.")

    def _action_unlock(self):
        target = self._get_target_file()
        if not target:
            messagebox.showwarning("안내", "암호를 해제할 PDF 파일을 선택하세요.")
            return

        pw = self.entry_sec_pw.get().strip()

        out_path = filedialog.asksaveasfilename(
            title="암호 해제된 PDF 저장",
            defaultextension=".pdf",
            filetypes=[("PDF 파일", "*.pdf")],
            initialfile=f"{os.path.splitext(os.path.basename(target))[0]}_해제.pdf"
        )
        if not out_path:
            return

        success = PdfToolkitEngine.unlock_pdf(target, pw, out_path)
        if success:
            self.lbl_status.configure(text="🔓 암호 해제 완료", fg=Colors.SUCCESS)
            ToastNotification.show(self, "PDF 암호가 성공적으로 해제되었습니다.")
        else:
            messagebox.showerror("오류", "암호 해제에 실패했습니다. 비밀번호를 다시 확인하세요.")

    def _action_extract_text(self):
        target = self._get_target_file()
        if not target:
            messagebox.showwarning("안내", "텍스트를 추출할 PDF 파일을 선택하세요.")
            return

        self.txt_pdf_preview.delete("1.0", "end")
        txt = PdfToolkitEngine.extract_text(target, max_pages=5)
        self.txt_pdf_preview.insert("1.0", txt)
        ToastNotification.show(self, "PDF 텍스트를 추출하여 미리보기에 표시했습니다.")

    # -------------------------------------------------------------
    # 탭 6: PDF 압축 최적화 (용량 줄이기)
    # -------------------------------------------------------------
    def _build_tab_compress(self):
        f = self.tab_compress
        tk.Label(f, text="PDF 문서 내 스트림 및 중복 객체를 최적화 압축하여 용량을 축소합니다.", font=Fonts.CAPTION, fg=Colors.TEXT, bg=Colors.CARD_BG).pack(anchor="w", pady=(0, 10))

        info_box = tk.Frame(f, bg=Colors.CHIP_BG, padx=14, pady=10, relief="solid", bd=1)
        info_box.pack(fill="x", pady=(0, 14))
        tk.Label(info_box, text="💡 팁: 에듀파인 또는 나이스 공문서 첨부 용량 제한(보통 10MB)을 초과할 때 유용합니다.", font=Fonts.TINY, fg=Colors.PRIMARY, bg=Colors.CHIP_BG).pack(anchor="w")

        PrimaryButton(f, text="🗜️ 선택한 PDF 압축 최적화 실행", command=self._action_compress_pdf).pack(fill="x", ipady=6, pady=(0, 10))

    def _action_compress_pdf(self):
        target = self._get_target_file()
        if not target:
            # 좌측 목록에 없으면 파일 다이얼로그 호출
            target = filedialog.askopenfilename(title="압축할 PDF 선택", filetypes=[("PDF 파일", "*.pdf")])
            if not target:
                return

        out_path = filedialog.asksaveasfilename(
            title="압축된 PDF 저장",
            defaultextension=".pdf",
            filetypes=[("PDF 파일", "*.pdf")],
            initialfile=f"{os.path.splitext(os.path.basename(target))[0]}_압축.pdf"
        )
        if not out_path:
            return

        try:
            import fitz
            orig_size = os.path.getsize(target)
            doc = fitz.open(target)
            doc.save(out_path, garbage=4, deflate=True, clean=True)
            doc.close()
            new_size = os.path.getsize(out_path)
            reduction = max(0, orig_size - new_size)
            pct = round((reduction / orig_size) * 100, 1) if orig_size > 0 else 0
            msg = f"용량 최적화 완료! {round(orig_size/1024, 1)}KB ➔ {round(new_size/1024, 1)}KB (약 {pct}% 절감)"
            self.lbl_status.configure(text=f"🗜️ {msg}", fg=Colors.SUCCESS)
            ToastNotification.show(self, msg)
            messagebox.showinfo("압축 완료", msg)
        except Exception as e:
            messagebox.showerror("오류", f"PDF 압축 중 오류: {e}")
