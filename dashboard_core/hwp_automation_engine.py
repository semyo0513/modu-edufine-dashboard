# -*- coding: utf-8 -*-
"""모두의 대시보드 - 한글 서식 자동화 & 범피스(Bumpice) 엔진 (hwp_automation_engine.py)
엑셀 명렬표 데이터와 한글(HWP/HWPX) 서식을 연동하여 상장, 위촉장, 통지표,
개별 안내장을 일괄 자동 생성(메일머지) 및 HWP/PDF 변환을 지원하는 고도화 엔진
"""
import os
import sys
import re
import shutil
import zipfile
import threading
from typing import List, Dict, Any, Tuple, Optional, Callable

try:
    import openpyxl
except ImportError:
    openpyxl = None


class HwpAutomationEngine:
    """한글(HWP/HWPX) 대량 서식 자동 생성 및 범피스 메일머지 엔진"""

    def __init__(self):
        self.excel_data: List[Dict[str, Any]] = []
        self.excel_columns: List[str] = []
        self.template_path: str = ""
        self.hwp_app = None
        self.is_running = False

    def load_excel_data(self, file_path: str) -> Tuple[List[str], List[Dict[str, Any]]]:
        """엑셀 파일에서 열 목록과 데이터 행 추출"""
        if not openpyxl:
            raise RuntimeError("openpyxl 라이브러리가 설치되어 있지 않습니다.")

        wb = openpyxl.load_workbook(file_path, data_only=True)
        sheet = wb.active
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            return [], []

        # 첫 번째 행을 헤더(열 이름)로 처리
        headers = [str(cell).strip() if cell is not None else f"열_{col_idx+1}" for col_idx, cell in enumerate(rows[0])]
        self.excel_columns = [h for h in headers if h]

        data = []
        for r in rows[1:]:
            if not any(r):
                continue
            row_dict = {}
            for col_idx, h in enumerate(self.excel_columns):
                val = r[col_idx] if col_idx < len(r) else ""
                row_dict[h] = str(val).strip() if val is not None else ""
            data.append(row_dict)

        self.excel_data = data
        return self.excel_columns, self.excel_data

    def set_template(self, file_path: str):
        """한글 서식 템플릿 파일(.hwp 또는 .hwpx) 경로 설정"""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"템플릿 파일이 존재하지 않습니다: {file_path}")
        self.template_path = file_path

    # ==========================================
    # 1. HWPX (Zip/XML) 기반 독립 치환 엔진
    # (한글 미설치 PC에서도 100% 동작)
    # ==========================================
    def process_hwpx_template(
        self,
        row_data: Dict[str, Any],
        output_hwpx_path: str,
        custom_mapping: Optional[Dict[str, str]] = None
    ) -> bool:
        """
        HWPX 서식 내의 {{키}} 토큰을 row_data의 매핑 값으로 치환하여 저장
        """
        if not self.template_path or not self.template_path.lower().endswith(".hwpx"):
            return False

        mapping = {}
        for col, val in row_data.items():
            mapping[f"{{{{{col}}}}}"] = val
            mapping[f"{{{col}}}"] = val
            mapping[f"[{col}]"] = val

        if custom_mapping:
            for token, col in custom_mapping.items():
                if col in row_data:
                    mapping[token] = row_data[col]

        temp_dir = output_hwpx_path + "_tmp"
        try:
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)

            with zipfile.ZipFile(self.template_path, 'r') as zin:
                zin.extractall(temp_dir)

            # Contents 폴더 내 xml 파일들 치환 (section0.xml 등)
            contents_dir = os.path.join(temp_dir, "Contents")
            if os.path.exists(contents_dir):
                for fname in os.listdir(contents_dir):
                    if fname.endswith(".xml"):
                        fpath = os.path.join(contents_dir, fname)
                        with open(fpath, "r", encoding="utf-8") as fx:
                            content = fx.read()
                        for placeholder, val in mapping.items():
                            content = content.replace(placeholder, str(val))
                        with open(fpath, "w", encoding="utf-8") as fx:
                            fx.write(content)

            # 다시 HWPX(zip)로 압축
            with zipfile.ZipFile(output_hwpx_path, 'w', zipfile.ZIP_DEFLATED) as zout:
                for root, dirs, files in os.walk(temp_dir):
                    for file in files:
                        full_p = os.path.join(root, file)
                        rel_p = os.path.relpath(full_p, temp_dir)
                        zout.write(full_p, rel_p)

            shutil.rmtree(temp_dir, ignore_errors=True)
            return True
        except Exception as e:
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)
            return False

    # ==========================================
    # 2. 한글 COM 자동화 (한컴오피스 HWP 연동)
    # ==========================================
    def init_hwp_com(self, visible: bool = False):
        """Win32com을 통해 백그라운드 한글 프로그램 실행 및 초기화"""
        try:
            import win32com.client
            hwp = win32com.client.Dispatch("HWPFrame.HwpObject")
            # 보안 승인 모듈 등록 시도
            try:
                hwp.RegisterModule("FilePathCheckDLL", "SecurityModule")
            except Exception:
                pass
            hwp.XHwpWindows.Item(0).Visible = visible
            self.hwp_app = hwp
            return True
        except Exception:
            self.hwp_app = None
            return False

    def close_hwp_com(self):
        """한글 COM 객체 안전 종료"""
        if self.hwp_app:
            try:
                self.hwp_app.Quit()
            except Exception:
                pass
            self.hwp_app = None

    def fill_hwp_fields(self, field_data: Dict[str, str]) -> bool:
        """한글 누름틀/필드(Field)에 데이터 채우기"""
        if not self.hwp_app:
            return False
        try:
            for field_name, value in field_data.items():
                self.hwp_app.PutFieldText(field_name, str(value))
            return True
        except Exception:
            return False

    # ==========================================
    # 3. 고도화 대량 일괄 생성 (배치 실행)
    # ==========================================
    def run_batch_generation(
        self,
        output_dir: str,
        filename_pattern: str = "{번호}_{이름}_{서식명}",
        combine_single_file: bool = True,
        convert_to_pdf: bool = False,
        custom_mapping: Optional[Dict[str, str]] = None,
        on_progress: Optional[Callable[[int, int, str], None]] = None,
        on_finish: Optional[Callable[[bool, str, List[str]], None]] = None
    ):
        """
        별도 스레드에서 대량 서식 생성(메일머지) 실행
        """
        def _worker():
            self.is_running = True
            os.makedirs(output_dir, exist_ok=True)
            created_files = []
            total = len(self.excel_data)

            if total == 0:
                if on_finish:
                    on_finish(False, "엑셀 명렬표에 생성할 데이터가 없습니다.", [])
                self.is_running = False
                return

            if not self.template_path or not os.path.exists(self.template_path):
                if on_finish:
                    on_finish(False, "지정된 한글 템플릿 서식을 찾을 수 없습니다.", [])
                self.is_running = False
                return

            is_hwpx = self.template_path.lower().endswith(".hwpx")
            stem = os.path.splitext(os.path.basename(self.template_path))[0]
            ext = os.path.splitext(self.template_path)[1]

            # 1. HWPX 직접 치환 모드
            if is_hwpx:
                for idx, row in enumerate(self.excel_data):
                    # 파일명 결정
                    fname = filename_pattern
                    for k, v in row.items():
                        fname = fname.replace(f"{{{k}}}", str(v))
                    fname = fname.replace("{서식명}", stem)
                    # 안전한 파일명
                    fname = re.sub(r'[\\/*?:"<>|]', "", fname).strip()
                    if not fname:
                        fname = f"{stem}_{idx+1:03d}"

                    out_path = os.path.join(output_dir, f"{fname}.hwpx")
                    success = self.process_hwpx_template(row, out_path, custom_mapping)
                    if success:
                        created_files.append(out_path)

                    if on_progress:
                        preview = f"{row.get('이름', row.get('성명', ''))} ({idx+1}/{total})"
                        on_progress(idx + 1, total, preview)

                msg = f"총 {len(created_files)}건의 HWPX 서식 생성이 완료되었습니다."
                if on_finish:
                    on_finish(True, msg, created_files)
                self.is_running = False
                return

            # 2. HWP COM 모드
            has_com = self.init_hwp_com(visible=False)
            if not has_com:
                # COM 실패 시 안내
                self.is_running = False
                if on_finish:
                    on_finish(False, "한컴오피스 HWP COM 객체를 시작할 수 없습니다. 서식을 .hwpx로 저장하여 사용하시거나 한컴오피스 설치를 확인하세요.", [])
                return

            try:
                for idx, row in enumerate(self.excel_data):
                    # 템플릿 열기
                    self.hwp_app.Open(self.template_path, "HWP", "forceopen:true")

                    # 필드명 및 문자열 치환
                    for col, val in row.items():
                        # 누름틀(필드) 입력
                        self.hwp_app.PutFieldText(col, str(val))
                        # {{열이름}} 문자열 찾기 및 바꾸기
                        try:
                            self.hwp_app.HAction.GetDefault("AllReplace", self.hwp_app.HParameterSet.HFindReplace.HSet)
                            self.hwp_app.HParameterSet.HFindReplace.FindString = f"{{{{{col}}}}}"
                            self.hwp_app.HParameterSet.HFindReplace.ReplaceString = str(val)
                            self.hwp_app.HParameterSet.HFindReplace.IgnoreMessage = 1
                            self.hwp_app.HAction.Execute("AllReplace", self.hwp_app.HParameterSet.HFindReplace.HSet)
                        except Exception:
                            pass

                    # 개별 파일명 생성
                    fname = filename_pattern
                    for k, v in row.items():
                        fname = fname.replace(f"{{{k}}}", str(v))
                    fname = fname.replace("{서식명}", stem)
                    fname = re.sub(r'[\\/*?:"<>|]', "", fname).strip()
                    if not fname:
                        fname = f"{stem}_{idx+1:03d}"

                    out_hwp = os.path.join(output_dir, f"{fname}.hwp")
                    self.hwp_app.SaveAs(out_hwp, "HWP")
                    created_files.append(out_hwp)

                    # PDF 일괄 변환 옵션
                    if convert_to_pdf:
                        out_pdf = os.path.join(output_dir, f"{fname}.pdf")
                        try:
                            self.hwp_app.SaveAs(out_pdf, "PDF")
                            created_files.append(out_pdf)
                        except Exception:
                            pass

                    if on_progress:
                        preview = f"{row.get('이름', row.get('성명', ''))} ({idx+1}/{total})"
                        on_progress(idx + 1, total, preview)

                msg = f"총 {len(self.excel_data)}명의 한글 서식 문서가 성공적으로 생성되었습니다."
                if on_finish:
                    on_finish(True, msg, created_files)
            except Exception as e:
                if on_finish:
                    on_finish(False, f"문서 생성 중 오류 발생: {e}", created_files)
            finally:
                self.close_hwp_com()
                self.is_running = False

        threading.Thread(target=_worker, daemon=True).start()

    @classmethod
    def convert_hwp_to_pdf(cls, hwp_path: str, pdf_path: str) -> bool:
        """단일 HWP 파일을 PDF로 변환"""
        try:
            import win32com.client
            hwp = win32com.client.Dispatch("HWPFrame.HwpObject")
            try:
                hwp.RegisterModule("FilePathCheckDLL", "SecurityModule")
            except Exception:
                pass
            hwp.XHwpWindows.Item(0).Visible = False
            hwp.Open(hwp_path, "HWP", "forceopen:true")
            hwp.SaveAs(pdf_path, "PDF")
            hwp.Quit()
            return True
        except Exception:
            return False
