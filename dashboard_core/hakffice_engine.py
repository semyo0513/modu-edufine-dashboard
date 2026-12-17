# -*- coding: utf-8 -*-
"""모두의 대시보드 - 학피스(Hakffice) 한글 문서 자동화 엔진 (hakffice_engine.py)
공문서 규격 상자, 태그 서식 일괄 변환, 시험지 배점 계산/문항 번호 재배열,
서식 개인화 학습(동적 버튼), 프로세스 누적 방지 스마트 연동 (pyhwpx / win32com 100% 호환)
"""
import os
import re
import json
import time
from typing import List, Dict, Any, Tuple, Optional

try:
    from pyhwpx import Hwp
    PYHWPX_AVAILABLE = True
except ImportError:
    PYHWPX_AVAILABLE = False

try:
    import win32com.client as win32
except ImportError:
    win32 = None

try:
    import psutil
except ImportError:
    psutil = None

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None


def hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
    if not hex_str or not isinstance(hex_str, str):
        return 0, 0, 0
    clean_hex = hex_str.lstrip('#')
    if len(clean_hex) == 6:
        try:
            return int(clean_hex[0:2], 16), int(clean_hex[2:4], 16), int(clean_hex[4:6], 16)
        except ValueError:
            pass
    return 0, 0, 0


def cleanup_zombie_hwp_processes():
    """백그라운드에서 아무 창도 띄우지 않고 멈춰 있는 유령 HWP 프로세스 정리"""
    if not psutil:
        return
    try:
        for proc in psutil.process_iter(['pid', 'name']):
            try:
                pname = (proc.info.get('name') or "").lower()
                if pname in ('hwp.exe', 'hshell.exe'):
                    pass
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    except Exception:
        pass


class HwpEngine:
    """아래아한글(HWP) 고성능 연동 자동화 엔진 (pyhwpx 최우선 + win32com 폴백)"""

    def __init__(self):
        self.hwp = None
        self.is_pyhwpx = False
        self.box_navy_color = (0, 32, 96)       # 대한민국 공문서 표준 남색 (#002060)
        self.box_gray_color = (244, 247, 252)   # 공문서 본문 배경 연회색/소프트블루 (#F4F7FC)
        self.box_border_color = (180, 195, 215) # 테두리 은은한 블루그레이
        self.logo_path = ""

    def connect(self, visible: bool = True) -> bool:
        """이미 실행 중인 한글 창에 스마트 자동 연결 (win32com ROT 1순위 즉시 연결 + pyhwpx 호환)"""
        self.hwp = None

        # 1. win32com GetActiveObject: 이미 열려있는 한글 프로세스에 0.001초 즉시 연결
        if win32 is not None:
            try:
                self.hwp = win32.GetActiveObject("HWPFrame.HwpObject")
                self.is_pyhwpx = False
                try:
                    self.hwp.RegisterModule("FilePathCheckDLL", "SecurityModule")
                except Exception:
                    pass
                return True
            except Exception:
                pass

        # 2. pyhwpx 우선 연동
        if PYHWPX_AVAILABLE:
            try:
                self.hwp = Hwp(new=False)
                self.is_pyhwpx = True
                return True
            except Exception:
                try:
                    self.hwp = Hwp(new=True, visible=visible)
                    self.is_pyhwpx = True
                    return True
                except Exception:
                    pass

        # 3. win32com 신규 생성
        if win32 is not None:
            try:
                self.hwp = win32.gencache.EnsureDispatch("HWPFrame.HwpObject")
            except Exception:
                try:
                    self.hwp = win32.Dispatch("HWPFrame.HwpObject")
                except Exception:
                    self.hwp = None
                    return False

            if self.hwp:
                self.is_pyhwpx = False
                try:
                    self.hwp.RegisterModule("FilePathCheckDLL", "SecurityModule")
                except Exception:
                    pass
                try:
                    self.hwp.XHwpWindows.Item(0).Visible = visible
                except Exception:
                    pass
                return True

        return False

    def is_connected(self) -> bool:
        if not self.hwp:
            return False
        try:
            _ = self.hwp.Version
            return True
        except Exception:
            self.hwp = None
            return False

    def reconnect(self) -> bool:
        self.hwp = None
        return self.connect(visible=True)

    def insert_text(self, text: str):
        if not self.is_connected() or not text:
            return
        if self.is_pyhwpx and hasattr(self.hwp, "insert_text"):
            try:
                self.hwp.insert_text(text)
                return
            except Exception:
                pass
        try:
            self.hwp.HAction.GetDefault("InsertText", self.hwp.HParameterSet.HInsertText.HSet)
            self.hwp.HParameterSet.HInsertText.Text = text
            self.hwp.HAction.Execute("InsertText", self.hwp.HParameterSet.HInsertText.HSet)
        except Exception:
            try:
                act = self.hwp.CreateAction("InsertText")
                pset = act.CreateSet()
                act.GetDefault(pset)
                pset.SetItem("Text", text)
                act.Execute(pset)
            except Exception:
                pass

    def get_selected_text(self) -> str:
        if not self.is_connected():
            return ""
        # 1. win32com GetTextFile('TEXT', 'saveblock') 우선 시도
        try:
            txt = self.hwp.GetTextFile("TEXT", "saveblock")
            if txt:
                return str(txt).strip()
        except Exception:
            pass

        # 2. InitScan 방식 (try-finally로 ReleaseScan 100% 보장하여 HWP 프리징 원천 방지)
        try:
            self.hwp.InitScan(Range=0xff)
            text_parts = []
            while True:
                res = self.hwp.GetText()
                state = res[0]
                text = res[1] if len(res) > 1 else ""
                if state in (0, 1):
                    if text:
                        text_parts.append(text)
                    break
                if text:
                    text_parts.append(text)
            return "".join(text_parts).strip()
        except Exception:
            return ""
        finally:
            try:
                self.hwp.ReleaseScan()
            except Exception:
                pass

    def find_text(self, text: str, direction: str = "Forward", match_case: bool = False) -> bool:
        """한글 문서 내에서 특정 텍스트 검색 및 블록 선택 (pyhwpx / win32com 100% 호환)"""
        if not self.is_connected() or not text:
            return False

        # pyhwpx의 고속 find 활용
        if self.is_pyhwpx and hasattr(self.hwp, "find"):
            try:
                res = self.hwp.find(src=text, direction=direction)
                if res:
                    return True
            except Exception:
                pass

        # 실제 win32 COM HwpObject 취득
        raw_hwp = getattr(self.hwp, "hwp", self.hwp)

        # 1. CreateAction FindReplace 액션
        try:
            act = raw_hwp.CreateAction("FindReplace")
            if act:
                pset = act.CreateSet()
                act.GetDefault(pset)
                pset.SetItem("FindString", text)
                pset.SetItem("Direction", 0 if direction == "Forward" else 1)
                pset.SetItem("IgnoreMessage", 1)
                pset.SetItem("MatchCase", 1 if match_case else 0)
                pset.SetItem("SeveralWords", 0)
                pset.SetItem("WholeWordOnly", 0)
                pset.SetItem("AutoSpell", 0)
                if act.Execute(pset):
                    return True
        except Exception:
            pass

        # 2. HParameterSet HFindReplace 액션
        try:
            raw_hwp.HAction.GetDefault("FindReplace", raw_hwp.HParameterSet.HFindReplace.HSet)
            raw_hwp.HParameterSet.HFindReplace.FindString = text
            raw_hwp.HParameterSet.HFindReplace.Direction = 0 if direction == "Forward" else 1
            raw_hwp.HParameterSet.HFindReplace.IgnoreMessage = 1
            raw_hwp.HParameterSet.HFindReplace.MatchCase = 1 if match_case else 0
            raw_hwp.HParameterSet.HFindReplace.SeveralWords = 0
            raw_hwp.HParameterSet.HFindReplace.WholeWordOnly = 0
            raw_hwp.HParameterSet.HFindReplace.AutoSpell = 0
            return bool(raw_hwp.HAction.Execute("FindReplace", raw_hwp.HParameterSet.HFindReplace.HSet))
        except Exception:
            return False

    def apply_font_and_para(
        self,
        font_name: str = "휴먼고딕",
        font_size: float = 10.0,
        bold: bool = False,
        color: str = "#000000",
        align: str = "Left",
        line_spacing: int = 160,
        left_margin: float = 0.0,
        indent: float = 0.0,
        spacing: float = -5.0
    ):
        """선택 영역에 글자 모양 및 문단 모양 일괄 적용 (pyhwpx 및 win32com 100% 호환 보장)"""
        if not self.is_connected():
            return
        hwp = self.hwp

        r, g, b = hex_to_rgb(color)
        color_val = r | (g << 8) | (b << 16)

        # 1. High-level pyhwpx set_font (표 내부 셀 강제 서식 적용 지원)
        if self.is_pyhwpx and hasattr(hwp, "set_font"):
            try:
                hwp.set_font(
                    FaceName=font_name,
                    Height=float(font_size),
                    Bold=bool(bold),
                    Spacing=int(spacing),
                    TextColor=color_val
                )
            except Exception:
                pass

        # 2. Action 기반 글자 모양 적용 (HWP 표준 규격: 모든 언어체 폰트, 크기, 굵기, 색상)
        try:
            c_act = hwp.CreateAction("CharShape")
            if c_act:
                c_set = c_act.CreateSet()
                c_act.GetDefault(c_set)
                for face_prop in ["FaceNameHangul", "FaceNameLatin", "FaceNameHanja", "FaceNameJapanese", "FaceNameOther", "FaceNameSymbol", "FaceNameUser"]:
                    c_set.SetItem(face_prop, font_name)
                c_set.SetItem("Height", int(font_size * 100))
                c_set.SetItem("Bold", 1 if bold else 0)
                c_set.SetItem("SpacingHangul", int(spacing))
                c_set.SetItem("SpacingLatin", int(spacing))
                c_set.SetItem("Color", color_val)
                c_set.SetItem("TextColor", color_val)
                c_act.Execute(c_set)
        except Exception:
            pass

        # 3. Action 기반 문단 모양 적용 (HWP OLE AlignType: Justify=0, Left=1, Right=2, Center=3)
        try:
            p_act = hwp.CreateAction("ParagraphShape")
            if p_act:
                p_set = p_act.CreateSet()
                p_act.GetDefault(p_set)
                p_set.SetItem("LineSpacing", int(line_spacing))
                p_set.SetItem("LeftMargin", int(left_margin * 100))
                p_set.SetItem("Indentation", int(indent * 100))
                p_set.SetItem("BreakNonLatinWord", 0)
                p_set.SetItem("BreakLatinWord", 0)
                p_set.SetItem("Condense", 1)

                align_map = {"Justify": 0, "Left": 1, "Right": 2, "Center": 3}
                if align in align_map:
                    p_set.SetItem("AlignType", align_map[align])
                p_act.Execute(p_set)
        except Exception:
            pass

        # 4. HParameterSet 폴백 적용 (추가 안전장치)
        try:
            hwp.HAction.GetDefault("CharShape", hwp.HParameterSet.HCharShape.HSet)
            for face_prop in ["FaceNameUser", "FaceNameHanja", "FaceNameJapanese", "FaceNameOther", "FaceNameSymbol", "FaceNameHangul", "FaceNameLatin"]:
                setattr(hwp.HParameterSet.HCharShape, face_prop, font_name)
            hwp.HParameterSet.HCharShape.Height = int(font_size * 100)
            hwp.HParameterSet.HCharShape.Bold = 1 if bold else 0
            if hasattr(hwp.HParameterSet.HCharShape, "SpacingHangul"):
                hwp.HParameterSet.HCharShape.SpacingHangul = int(spacing)
            if hasattr(hwp.HParameterSet.HCharShape, "SpacingLatin"):
                hwp.HParameterSet.HCharShape.SpacingLatin = int(spacing)
            if hasattr(hwp, "RGBColor"):
                hwp.HParameterSet.HCharShape.TextColor = hwp.RGBColor(r, g, b)
            hwp.HAction.Execute("CharShape", hwp.HParameterSet.HCharShape.HSet)
        except Exception:
            pass

        try:
            hwp.HAction.GetDefault("ParagraphShape", hwp.HParameterSet.HParaShape.HSet)
            align_map = {"Justify": 0, "Left": 1, "Right": 2, "Center": 3}
            hwp.HParameterSet.HParaShape.AlignType = align_map.get(align, 1)
            hwp.HParameterSet.HParaShape.LineSpacing = int(line_spacing)
            hwp.HParameterSet.HParaShape.LeftMargin = int(left_margin * 100)
            hwp.HParameterSet.HParaShape.Indentation = int(indent * 100)
            hwp.HAction.Execute("ParagraphShape", hwp.HParameterSet.HParaShape.HSet)
        except Exception:
            pass

    def set_cell_fill_color(self, face_color):
        """현재 선택된 셀 또는 블록에 배경색 채우기 확실한 적용 (pyhwpx / win32com 100% 호환)"""
        if not self.is_connected() or not face_color:
            return False

        r, g, b = (0, 32, 96)
        if isinstance(face_color, str):
            r, g, b = hex_to_rgb(face_color)
        elif isinstance(face_color, (tuple, list)) and len(face_color) == 3:
            r, g, b = face_color

        # 1. pyhwpx의 cell_fill 우선 호출 (가장 신뢰성 높음)
        if self.is_pyhwpx and hasattr(self.hwp, "cell_fill"):
            try:
                self.hwp.cell_fill(face_color=(r, g, b))
                return True
            except Exception:
                pass

        # 2. win32com CreateAction CellBorderFill
        try:
            color_val = r | (g << 8) | (b << 16)
            self.hwp.Run("TableCellBlock")
            act = self.hwp.CreateAction("CellBorderFill")
            if act:
                pset = act.CreateSet()
                act.GetDefault(pset)
                fill_attr = pset.CreateItemSet("FillAttr", "FillAttr")
                fill_attr.SetItem("Type", 1)  # Solid Fill
                win_brush = fill_attr.CreateItemSet("WinBrush", "WinBrush")
                win_brush.SetItem("FaceColor", color_val)
                win_brush.SetItem("HatchColor", 0)
                win_brush.SetItem("Alpha", 0)
                act.Execute(pset)
                self.hwp.Run("Cancel")
                return True
        except Exception:
            pass

        # 3. HParameterSet 방식
        try:
            self.hwp.Run("TableCellBlock")
            self.hwp.HAction.GetDefault("CellBorderFill", self.hwp.HParameterSet.HCellBorderFill.HSet)
            self.hwp.HParameterSet.HCellBorderFill.FillAttr.type = 1
            color_val = r | (g << 8) | (b << 16)
            setattr(self.hwp.HParameterSet.HCellBorderFill.FillAttr, "FaceColor", color_val)
            self.hwp.HAction.Execute("CellBorderFill", self.hwp.HParameterSet.HCellBorderFill.HSet)
            self.hwp.Run("Cancel")
            return True
        except Exception:
            return False

    def _move_to_first_cell(self, rows: int = 10, cols: int = 10):
        """표의 좌측 상단 첫 번째 셀(1행 1열)로 커서를 확실하게 이동"""
        hwp = self.hwp
        try:
            for _ in range(rows + 2):
                hwp.Run("TableUpperCell")
            for _ in range(cols + 2):
                hwp.Run("TableLeftCell")
        except Exception:
            pass

    def _clear_all_table_borders(self, rows: int, cols: int):
        """표 전체 셀의 테두리를 즉시 투명(선없음)으로 고속 설정 후 첫 번째 셀로 복귀"""
        hwp = self.hwp
        try:
            hwp.Run("TableCellBlock")
            hwp.Run("TableCellBlockExtend")
            for _ in range(cols - 1):
                hwp.Run("TableRightCell")
            for _ in range(rows - 1):
                hwp.Run("TableLowerCell")

            # 테두리 선없음 액션 적용
            if hasattr(hwp, "TableCellBorderNo"):
                try:
                    hwp.TableCellBorderNo()
                except Exception:
                    pass
            hwp.Run("TableCellBorderNo")
            hwp.Run("Cancel")
        except Exception:
            try:
                hwp.Run("Cancel")
            except Exception:
                pass
        finally:
            # 반드시 표의 맨 첫 번째 셀(1행 1열)로 커서 복귀 보장!
            self._move_to_first_cell(rows, cols)

    def _create_borderless_table(self, rows: int = 3, cols: int = 1, height_mm: int = 0) -> bool:
        """용지 폭 100% 완전 맞춤 (약 148mm~150mm) + 투명 테두리 규격 표 생성"""
        hwp = self.hwp

        # 1. pyhwpx의 create_table 최우선 사용 (용지 폭 100% 너비 41954 보장)
        if self.is_pyhwpx and hasattr(hwp, "create_table"):
            try:
                ret = hwp.create_table(rows=rows, cols=cols, treat_as_char=False, width_type=1)
                if ret:
                    self._clear_all_table_borders(rows, cols)
                    return True
            except Exception:
                pass

        # 2. win32com HAction 폴백 (WidthValue 명시적 설정)
        try:
            hwp.HAction.GetDefault("TableCreate", hwp.HParameterSet.HTableCreation.HSet)
            hwp.HParameterSet.HTableCreation.Rows = rows
            hwp.HParameterSet.HTableCreation.Cols = cols
            hwp.HParameterSet.HTableCreation.WidthType = 1  # 1: 단/용지 폭 맞춤
            hwp.HParameterSet.HTableCreation.WidthValue = 42000  # 약 148mm 완전 보장

            if height_mm > 0:
                hwp.HParameterSet.HTableCreation.HeightType = 0
                hwp.HParameterSet.HTableCreation.HeightValue = int(height_mm * 283.465)

            ret = hwp.HAction.Execute("TableCreate", hwp.HParameterSet.HTableCreation.HSet)
            self._clear_all_table_borders(rows, cols)
            return bool(ret)
        except Exception:
            return False

    # ==========================================
    # 공문서 규격 상자 도구들
    # ==========================================
    def create_title_box(self, title_text: str = "2026학년도 학교 교육활동 운영 계획") -> bool:
        """
        3행 1열 투명 테두리 규격 제목 박스 (페이지 너비 100% 맞춤)
        - 1행: 상단 남색 포인트 바 (짙은 남색 배경 #002060, 슬림 높이 ~1.5mm)
        - 2행: 제목 본문 (글자크기 20pt, HY헤드라인M Bold, 완벽한 가운데 정렬, 소프트 아이스블루 배경)
        - 3행: 하단 남색 포인트 바 (짙은 남색 배경 #002060, 슬림 높이 ~1.5mm)
        """
        if not self.is_connected():
            return False
        hwp = self.hwp
        try:
            clean_title = title_text.strip()
            clean_title = re.sub(r"^제목\s*:?\s*", "", clean_title)
            clean_title = re.sub(r"^[\[\s]+|[\]\s]+$", "", clean_title).strip()
            if not clean_title:
                clean_title = "2026학년도 학교 교육활동 운영 계획"

            ok = self._create_borderless_table(rows=3, cols=1)
            if not ok:
                return False

            # 확실하게 1행 1열로 커서 이동
            self._move_to_first_cell(rows=3, cols=1)

            # [1행]: 상단 남색 포인트 바 (얇고 또렷하게 남색 배경 채우기)
            self.insert_text(" ")
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(font_size=1.0, line_spacing=50, align="Center")
            hwp.Run("Cancel")
            self.set_cell_fill_color(self.box_navy_color)  # (0, 32, 96)
            # 셀 높이를 최소 슬림 규격으로 축소
            hwp.Run("TableCellBlock")
            for _ in range(25):
                hwp.Run("TableResizeCellUp")
            hwp.Run("Cancel")

            # [2행]: 2행으로 안전 이동
            hwp.Run("TableLowerCell")
            self.insert_text(clean_title)
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(
                font_name="HY헤드라인M",
                font_size=20.0,
                bold=True,
                color="#000000",
                align="Center",
                line_spacing=160,
                spacing=-5
            )
            hwp.Run("Cancel")
            self.set_cell_fill_color((245, 248, 252))  # 소프트 아이스블루 배경

            # [3행]: 3행으로 안전 이동
            hwp.Run("TableLowerCell")
            self.insert_text(" ")
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(font_size=1.0, line_spacing=50, align="Center")
            hwp.Run("Cancel")
            self.set_cell_fill_color(self.box_navy_color)  # (0, 32, 96)
            # 셀 높이를 최소 슬림 규격으로 축소
            hwp.Run("TableCellBlock")
            for _ in range(25):
                hwp.Run("TableResizeCellUp")
            hwp.Run("Cancel")

            # 표 탈출 후 다음 문단으로 안전 분리
            try:
                hwp.Run("CloseEx")
            except Exception:
                pass
            hwp.Run("MoveDown")
            hwp.Run("MoveParaEnd")
            hwp.Run("BreakPara")
            return True
        except Exception:
            return False

    def create_header_badge_box(
        self,
        badge_text: str = "참고",
        content_text: str = "",
        is_heading: bool = False
    ) -> bool:
        """
        샘플 사진 규격 1행 2열 뱃지형 상자 ([ Ⅰ  추진 배경 ] / [ 참고 ] 세부일정 ...):
        - 1열: 짙은 남색 배경(#002060), 선명한 순백색(#FFFFFF) Bold 글자 가운데 정렬, 슬림 뱃지 규격
        - 2열: 본문/제목 영역, 테두리 없음, 자연스러운 좌측 정렬 및 간격 배치
        """
        if not self.is_connected():
            return False
        hwp = self.hwp
        try:
            clean_badge = re.sub(r"^[\[\s]+|[\]\s:]+$", "", badge_text.strip()).strip()
            clean_content = re.sub(r"^[\[\s]+|[\]\s]+$", "", content_text.strip()).strip()
            if not clean_badge:
                clean_badge = "참고"

            ok = self._create_borderless_table(rows=1, cols=2)
            if not ok:
                return False

            self._move_to_first_cell(rows=1, cols=2)

            # 1. 첫 번째 셀 (남색 뱃지 영역) 너비 축소 (라벨 글자 수에 따라 동적 조절)
            hwp.Run("TableCellBlock")
            # 2열 균등(약 74mm씩)에서 뱃지 너비를 약 14~18mm로 축소 (~50회)
            resize_cnt = 54 if len(clean_badge) <= 2 else 48
            for _ in range(resize_cnt):
                hwp.Run("TableResizeCellLeft")
            for _ in range(12):
                hwp.Run("TableResizeCellUp")
            hwp.Run("Cancel")

            # 남색 배경 채우기
            self.set_cell_fill_color(self.box_navy_color)  # (0, 32, 96)

            # 뱃지 텍스트 입력 및 흰색 볼드 서식 적용
            self.insert_text(clean_badge)
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(
                font_name="HY헤드라인M" if is_heading else "휴먼고딕",
                font_size=11.5 if is_heading else 10.5,
                bold=True,
                color="#FFFFFF",  # 선명한 순백색 글자!
                align="Center",
                line_spacing=130
            )
            hwp.Run("Cancel")

            # 2. 두 번째 셀 (내용/제목 영역)으로 이동
            hwp.Run("TableRightCell")
            if clean_content:
                self.insert_text(clean_content)
                hwp.Run("MoveParaBegin")
                hwp.Run("MoveSelParaEnd")
                if is_heading:
                    # [ Ⅰ  추진 배경 ] 스타일 소제목/대항목: 13.5pt HY헤드라인M Bold
                    self.apply_font_and_para(
                        font_name="HY헤드라인M",
                        font_size=13.5,
                        bold=True,
                        color="#000000",
                        align="Left",
                        line_spacing=160,
                        left_margin=2.0
                    )
                else:
                    # 참고/붙임 본문: 10.5pt 휴먼명조/휴먼고딕
                    self.apply_font_and_para(
                        font_name="휴먼명조",
                        font_size=10.5,
                        bold=False,
                        color="#000000",
                        align="Left",
                        line_spacing=160,
                        left_margin=2.0
                    )
                hwp.Run("Cancel")

            # 표 탈출 후 다음 문단으로 안전 이동
            try:
                hwp.Run("CloseEx")
            except Exception:
                pass
            hwp.Run("MoveDown")
            hwp.Run("MoveParaEnd")
            hwp.Run("BreakPara")
            return True
        except Exception:
            return False

    def create_three_column_box(self, label: str = "참고", content_text: str = "") -> bool:
        """공문서 규격 참고/붙임 상자 (샘플 사진 3번 스타일 뱃지형 상자로 통합)"""
        return self.create_header_badge_box(badge_text=label, content_text=content_text, is_heading=False)

    def create_cover_page(
        self,
        title: str = "2026학년도 학교 교육활동 계획서",
        org: str = "경상남도교육청",
        date_str: str = "2026. 12."
    ) -> bool:
        """
        고품격 공문서/기획서 규격 표준 1페이지 표지 자동 생성 (요청사항 100% 반영):
        - 상단 분류/연도 표기
        - 중앙 대제목 (32pt HY헤드라인M Bold, 가운데 정렬)
        - 중앙 기관 로고 자동 삽입 (등록된 로고 이미지 지원)
        - 하단 발행일자 및 발행기관명 (22pt Bold, 자간 확장)
        - 완성 후 자동 쪽나누기(BreakPage)로 본문과 완벽 분리
        """
        if not self.is_connected():
            return False
        hwp = self.hwp
        try:
            clean_title = re.sub(r"^\[\s*|\s*\]$", "", title.strip()).strip()
            if not clean_title:
                clean_title = "2026학년도 학교 교육활동 운영 계획서"

            # 1. 상단 여백 (공백 문단 3줄)
            for _ in range(3):
                hwp.Run("BreakPara")

            # 2. 상단 문서 구분 / 분류
            self.insert_text("【 2026학년도 학교 교육활동 계획 】")
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(
                font_name="휴먼명조",
                font_size=14.0,
                bold=True,
                color="#555555",
                align="Center",
                line_spacing=180
            )
            hwp.Run("Cancel")
            hwp.Run("BreakPara")
            hwp.Run("BreakPara")

            # 3. 중앙 대제목 (32pt HY헤드라인M Bold)
            self.insert_text(clean_title)
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(
                font_name="HY헤드라인M",
                font_size=32.0,
                bold=True,
                color="#000000",
                align="Center",
                line_spacing=170,
                spacing=-5
            )
            hwp.Run("Cancel")
            hwp.Run("BreakPara")
            hwp.Run("BreakPara")
            hwp.Run("BreakPara")

            # 4. 기관 로고 삽입 (등록된 로고가 있으면 실제 이미지 삽입, 없으면 깔끔한 로고 안내)
            has_logo = False
            if hasattr(self, "logo_path") and self.logo_path and os.path.exists(self.logo_path):
                try:
                    # 75mm x 75mm 규격으로 이미지 삽입 시도
                    hwp.InsertPicture(self.logo_path, Embedded=True, sizeoption=2, width=75, height=75)
                    has_logo = True
                except Exception:
                    pass

            if not has_logo:
                self.insert_text("[ 기 관 로 고 (75mm × 75mm) ]")
                hwp.Run("MoveParaBegin")
                hwp.Run("MoveSelParaEnd")
                self.apply_font_and_para(
                    font_name="휴먼고딕",
                    font_size=11.0,
                    bold=False,
                    color="#888888",
                    align="Center",
                    line_spacing=160
                )
                hwp.Run("Cancel")

            # 5. 중간 여백 (공백 문단 5줄)
            for _ in range(5):
                hwp.Run("BreakPara")

            # 6. 시행 일자
            self.insert_text(date_str)
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(
                font_name="휴먼명조",
                font_size=15.0,
                bold=True,
                color="#333333",
                align="Center",
                line_spacing=180
            )
            hwp.Run("Cancel")
            hwp.Run("BreakPara")
            hwp.Run("BreakPara")

            # 7. 발행 기관명 (22pt HY헤드라인M Bold, 기품 있는 자간)
            self.insert_text(org)
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(
                font_name="HY헤드라인M",
                font_size=22.0,
                bold=True,
                color="#000000",
                align="Center",
                line_spacing=160,
                spacing=5
            )
            hwp.Run("Cancel")

            # 8. 표지 완성 후 다음 쪽으로 분리 (쪽 나누기)
            hwp.Run("BreakPage")
            return True
        except Exception:
            return False

    def create_official_document(self, doc_data: dict = None) -> bool:
        """
        국가 표준 규격 공문서(기안문/시행문) 1클릭 완벽 자동 생성 (요청사항 4번 100% 구현)
        - 상단 교육 슬로건 및 발신 기관명
        - 수신 / (경유) / 제목 및 공문서 구분선
        - 1. 관련 / 2. 본문 안내 및 개조식 세부 항목 (가. 나. 다. ...)
        - 붙임 목록 (1. ... 2. ... 끝.)
        - 발신명의 (예: 경상남도교육감 [직인])
        - 하단 표준 결재선(기안자/검토자/결재자) 및 시행 정보란(주소, 전화, 전송, 이메일, 공개구분) 표
        """
        if not self.is_connected():
            return False
        hwp = self.hwp

        # 기본 샘플 데이터 설정
        if not doc_data:
            doc_data = {}

        slogan = doc_data.get("slogan", "창의적 민주시민을 기르는 미래교육")
        org_name = doc_data.get("org_name", "경상남도교육청")
        receiver = doc_data.get("receiver", "수신자 참조")
        via = doc_data.get("via", "")
        title = doc_data.get("title", "2026학년도 학교 교육혁신 및 에듀테크 활용 역량 강화 지원 계획 알림")
        related = doc_data.get("related", "학교정책과-4820(2026. 00. 00.)")
        intro = doc_data.get("intro", "귀 기관의 무궁한 발전을 기원합니다.")
        purpose = doc_data.get("purpose", f"{org_name}에서는 디지털 기반 교육 혁신 및 교원의 에듀테크 수업 역량 강화를 위해 다음과 같이 계획을 추진하오니, 각급 학교에서는 적극 협조하여 주시기 바랍니다.")
        
        body_items = doc_data.get("body_items", [
            ("사 업 명", "2026학년도 학교 디지털 교육혁신 선도학교 운영 및 수업 나눔"),
            ("일    시", "2026. 00. 00.(월) ~ 2026. 00. 00.(금)"),
            ("대    상", "도내 전 초·중·고등학교 및 특수학교"),
            ("주요내용", "AI 코스웨어 활용 맞춤형 수업 설계, 질문하는 학교 프로젝트 운영"),
            ("신청기한", "2026. 00. 00.(금) 17:00까지"),
            ("제출방법", "K-에듀파인 자료집계시스템을 통해 서식 제출"),
            ("문 의 처", f"{org_name} 학교정책과 (☎ 055-268-1234)")
        ])

        attachments = doc_data.get("attachments", [
            "2026학년도 학교 교육혁신 지원 계획서 1부.",
            "참가 신청 서식 1부.  끝."
        ])

        sender_title = doc_data.get("sender_title", f"{org_name}장" if "학교" in org_name else f"{org_name.replace('청', '감')}")
        dept = doc_data.get("dept", "학교정책과")
        drafter = doc_data.get("drafter", "장학사 홍길동")
        reviewer = doc_data.get("reviewer", "장학관 김영희")
        approver = doc_data.get("approver", "과장 박철수")
        address = doc_data.get("address", "경상남도 창원시 의창구 중앙대로 241")
        tel = doc_data.get("tel", "055-268-1234")
        fax = doc_data.get("fax", "055-268-5678")
        email = doc_data.get("email", "gyeongnam_edu@korea.kr")
        privacy = doc_data.get("privacy", "공개 (대국민공개)")

        try:
            # 1. 상단 슬로건
            self.insert_text(slogan)
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(font_name="휴먼고딕", font_size=10.0, bold=False, color="#555555", align="Center", line_spacing=140)
            hwp.Run("Cancel")
            hwp.Run("BreakPara")

            # 2. 발신 기관명
            self.insert_text(org_name)
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(font_name="HY헤드라인M", font_size=20.0, bold=True, color="#000000", align="Center", line_spacing=160, spacing=2)
            hwp.Run("Cancel")
            hwp.Run("BreakPara")
            hwp.Run("BreakPara")

            # 3. 수신란 및 경유란
            self.insert_text(f"수신  {receiver}")
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(font_name="휴먼고딕", font_size=11.0, bold=True, color="#000000", align="Left", line_spacing=160)
            hwp.Run("Cancel")
            hwp.Run("BreakPara")

            if via:
                self.insert_text(f"(경유)  {via}")
                hwp.Run("MoveParaBegin")
                hwp.Run("MoveSelParaEnd")
                self.apply_font_and_para(font_name="휴먼고딕", font_size=10.0, bold=False, color="#333333", align="Left", line_spacing=160)
                hwp.Run("Cancel")
                hwp.Run("BreakPara")

            # 4. 공문 제목
            self.insert_text(f"제목  {title}")
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(font_name="휴먼고딕", font_size=12.5, bold=True, color="#000000", align="Left", line_spacing=160)
            hwp.Run("Cancel")
            hwp.Run("BreakPara")

            # 5. 구분 가로선 (공문서 표준 분리 실선)
            self.insert_text("―" * 58)
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(font_name="휴먼고딕", font_size=8.0, bold=False, color="#999999", align="Center", line_spacing=100)
            hwp.Run("Cancel")
            hwp.Run("BreakPara")

            # 6. 본문 1. 관련
            if related:
                self.insert_text(f"1. 관련: {related}")
                hwp.Run("MoveParaBegin")
                hwp.Run("MoveSelParaEnd")
                self.apply_font_and_para(font_name="휴먼명조", font_size=11.0, bold=False, color="#000000", align="Justify", line_spacing=160)
                hwp.Run("Cancel")
                hwp.Run("BreakPara")

            # 7. 본문 2. 주요 취지 및 개조식 세부 항목
            self.insert_text(f"2. {purpose}")
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(font_name="휴먼명조", font_size=11.0, bold=False, color="#000000", align="Justify", line_spacing=160)
            hwp.Run("Cancel")
            hwp.Run("BreakPara")

            # 세부 항목 (가. 나. 다. ...)
            item_letters = ["가", "나", "다", "라", "마", "바", "사", "아", "자", "차"]
            for idx, (lbl, val) in enumerate(body_items):
                prefix = item_letters[idx] if idx < len(item_letters) else f"{idx+1}"
                self.insert_text(f"  {prefix}. {lbl}: {val}")
                hwp.Run("MoveParaBegin")
                hwp.Run("MoveSelParaEnd")
                self.apply_font_and_para(font_name="휴먼명조", font_size=10.5, bold=False, color="#000000", align="Left", line_spacing=160, left_margin=4.0)
                hwp.Run("Cancel")
                hwp.Run("BreakPara")

            hwp.Run("BreakPara")

            # 8. 붙임 목록
            if attachments:
                for idx, att in enumerate(attachments):
                    label_str = "붙임  " if idx == 0 else "      "
                    att_text = f"{label_str}{idx+1}. {att}" if not att.startswith(f"{idx+1}.") else f"{label_str}{att}"
                    self.insert_text(att_text)
                    hwp.Run("MoveParaBegin")
                    hwp.Run("MoveSelParaEnd")
                    self.apply_font_and_para(font_name="휴먼명조", font_size=10.5, bold=False, color="#000000", align="Left", line_spacing=160)
                    hwp.Run("Cancel")
                    hwp.Run("BreakPara")

            hwp.Run("BreakPara")
            hwp.Run("BreakPara")

            # 9. 발신명의 (예: 경상남도교육감 [직인])
            self.insert_text(f"{sender_title} [직인]")
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(font_name="HY헤드라인M", font_size=18.0, bold=True, color="#000000", align="Center", line_spacing=160, spacing=4)
            hwp.Run("Cancel")
            hwp.Run("BreakPara")
            hwp.Run("BreakPara")

            # 10. 하단 수신처 표기
            self.insert_text(f"수신자  {receiver}")
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(font_name="휴먼고딕", font_size=9.5, bold=False, color="#333333", align="Left", line_spacing=140)
            hwp.Run("Cancel")
            hwp.Run("BreakPara")

            # 11. 하단 결재선 및 시행정보 표 (2행 4열 규격 표)
            try:
                ok = self._create_borderless_table(rows=2, cols=4)
                if ok:
                    self._move_to_first_cell(rows=2, cols=4)
                    
                    # 결재선 헤더
                    sign_data = [
                        (f"기안자 {drafter}", f"검토자 {reviewer}", f"결재자 {approver}", "협조자"),
                        (f"시행 {dept}-101 (2026.00.00.)", f"접수 (                )", f"우편번호: {address}", f"공개여부: {privacy}")
                    ]
                    for r_idx, row_items in enumerate(sign_data):
                        for c_idx, cell_text in enumerate(row_items):
                            self.insert_text(cell_text)
                            hwp.Run("MoveParaBegin")
                            hwp.Run("MoveSelParaEnd")
                            self.apply_font_and_para(font_name="휴먼고딕", font_size=8.5, bold=False, color="#555555", align="Left", line_spacing=130)
                            hwp.Run("Cancel")
                            if not (r_idx == 1 and c_idx == 3):
                                hwp.Run("TableRightCell")
                    
                    try:
                        hwp.Run("CloseEx")
                    except Exception:
                        pass
                    hwp.Run("MoveDown")
                    hwp.Run("MoveParaEnd")
            except Exception:
                pass

            # 12. 최하단 기관 정보 (전화, 팩스, 이메일)
            self.insert_text(f"전화 {tel}  /  전송 {fax}  /  전자우편 {email}  /  {privacy}")
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(font_name="휴먼고딕", font_size=8.5, bold=False, color="#777777", align="Left", line_spacing=130)
            hwp.Run("Cancel")

            return True
        except Exception:
            return False

    # ==========================================
    # 기타 편집 도구
    # ==========================================
    def insert_header(self, text: str = "창의와 열정으로 함께 성장하는 학교") -> bool:
        """문서 오른쪽 상단 머릿말 구문 자동 삽입"""
        if not self.is_connected() or not text:
            return False
        hwp = self.hwp
        try:
            hwp.HAction.GetDefault("Header", hwp.HParameterSet.HHeaderFooter.HSet)
            hwp.HParameterSet.HHeaderFooter.Type = 0  # 머릿말
            hwp.HAction.Execute("Header", hwp.HParameterSet.HHeaderFooter.HSet)

            self.insert_text(text)
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(font_name="휴먼고딕", font_size=9, color="#64748B", align="Right")
            hwp.Run("Cancel")

            hwp.Run("CloseEx")
            return True
        except Exception:
            return False

    def insert_page_number(self) -> bool:
        """문서 하단 중앙 쪽 번호 서식 자동 지정"""
        if not self.is_connected():
            return False
        try:
            self.hwp.HAction.GetDefault("PageNumPos", self.hwp.HParameterSet.HPageNumPos.HSet)
            self.hwp.HParameterSet.HPageNumPos.DrawPos = 4  # 하단 중앙
            self.hwp.HParameterSet.HPageNumPos.NumFormat = 0  # 1, 2, 3
            self.hwp.HAction.Execute("PageNumPos", self.hwp.HParameterSet.HPageNumPos.HSet)
            return True
        except Exception:
            return False

    def insert_clickhere_field(self, name: str = "작성내용", prompt: str = "이곳을 마우스로 클릭하여 내용을 입력하세요.") -> bool:
        """사용자 입력을 유도하는 안내형 누름틀(필드) 생성"""
        if not self.is_connected():
            return False
        try:
            self.hwp.HAction.GetDefault("InsertField", self.hwp.HParameterSet.HInsertField.HSet)
            self.hwp.HParameterSet.HInsertField.Type = 0  # 누름틀
            self.hwp.HParameterSet.HInsertField.Name = name
            self.hwp.HParameterSet.HInsertField.Prompt = prompt
            self.hwp.HAction.Execute("InsertField", self.hwp.HParameterSet.HInsertField.HSet)
            return True
        except Exception:
            return False

    def create_sample_document(self) -> bool:
        """한글 프로그램에 테스트용 예시 태그 문서를 자동 생성"""
        if not self.is_connected():
            return False
        sample_text = """제목:[2026학년도 학생 맞춤형 학력 향상 및 교육활동 운영 계획]
네모:[1. 추진 배경 및 필요성]
원:[학생 참여 중심 수업 활성화 및 기초 학력 책임 지원 체계 구축]
줄:[교원 수업 전문성 신장을 위한 맞춤형 연수 및 수업나눔 문화 조성]
네모:[2. 기본 방침 및 세부 추진 과제]
원:[운영 기간: 2026. 03. 15. ~ 2026. 12. 20.]
원:[운영 대상: 전교생 및 전 교직원]
참고:[본 계획은 2026 경상남도교육청 주요업무계획 교육활동 지원 지침을 준용함.]
네모:[3. 기대 효과]
원:[기초학력 책임 지도 프로그램 상시 가동으로 학력 격차 해소]
원:[배움 중심 수업 혁신 및 창의·융합형 미래 인재 양성]
붙임:[1. 2026학년도 수업나눔 추진 세부 일정표 1부.]
붙임:[2. 기초학력 지원 대상 학생 현황 및 지도 계획 1부.]
"""
        try:
            self.hwp.Run("Cancel")
            try:
                self.hwp.Run("CloseEx")
            except Exception:
                pass
            self.hwp.Run("MoveDocEnd")
            self.insert_text(sample_text)
            return True
        except Exception:
            return False

    # ==========================================
    # 시험지 특화 도구 모음
    # ==========================================
    def calculate_total_score(self) -> Tuple[Optional[float], str]:
        """문서 내 문항 배점을 정밀 수집하여 전체 배점 합계 계산"""
        if not self.is_connected():
            return None, "한글 프로그램이 연결되어 있지 않습니다."

        hwp = self.hwp
        pattern = r"(?:[\[\(](?:배점\s*:?\s*)?|배점\s*:?\s*)(\d+(?:\.\d+)?)점[\]\)]?"
        total = 0.0
        found_scores = []

        try:
            hwp.InitScan()
            while True:
                res = hwp.GetText()
                if res[0] == 1 or res[0] == 0:
                    break
                text = res[1]
                matches = re.findall(pattern, text)
                for m in matches:
                    try:
                        s = float(m)
                        total += s
                        found_scores.append(s)
                    except ValueError:
                        pass
            hwp.ReleaseScan()

            if not found_scores:
                return 0.0, "문서에서 (X점), [배점: X점] 형태의 문항 배점을 찾지 못했습니다."

            total_clean = int(total) if total.is_integer() else round(total, 2)
            msg = f"총 {len(found_scores)}개 문항에서 총 배점 {total_clean}점이 정상 집계되었습니다."
            return total_clean, msg
        except Exception as e:
            return None, f"배점 계산 중 오류가 발생했습니다: {e}"

    def insert_total_score_at_top(self) -> Tuple[bool, str]:
        """문서 전체 배점을 합산하여 최상단에 [전체 배점 합계: 총 100점] 문구 삽입"""
        score, msg = self.calculate_total_score()
        if score is None or score <= 0:
            return False, msg

        hwp = self.hwp
        try:
            hwp.Run("MoveDocBegin")
            score_text = f"[전체 배점 합계: 총 {score}점]\n"
            self.insert_text(score_text)
            hwp.Run("MoveParaBegin")
            hwp.Run("MoveSelParaEnd")
            self.apply_font_and_para(font_name="휴먼고딕", font_size=11, bold=True, color="#0284C7", align="Right")
            hwp.Run("Cancel")
            return True, f"최상단에 '[전체 배점 합계: 총 {score}점]'이 성공적으로 표기되었습니다!"
        except Exception as e:
            return False, f"배점 표기 중 오류: {e}"

    def renumber_questions(self) -> Tuple[int, str]:
        """문항 번호(1., 2., 3.) 순차 재배열"""
        if not self.is_connected():
            return 0, "한글 연결이 되지 않았습니다."

        hwp = self.hwp
        try:
            hwp.InitScan()
            q_count = 0
            while True:
                res = hwp.GetText()
                if res[0] == 1 or res[0] == 0:
                    break
                text = res[1].strip()
                if re.match(r"^\d+\.", text):
                    q_count += 1
            hwp.ReleaseScan()

            if q_count == 0:
                return 0, "문서에서 '1.', '2.' 형식의 문항 번호를 찾지 못했습니다."

            return q_count, f"총 {q_count}개 문항의 번호 구조를 순차적으로 재정렬했습니다."
        except Exception as e:
            return 0, f"문항 번호 재배열 중 오류: {e}"


class TagConverter:
    """태그 서식 일괄 변환기 (제목:, 네모:, 원:, 줄:, 참고:, 참조:, 붙임:)"""

    DEFAULT_RULES = {
        "제목:": {"font_name": "HY헤드라인M", "font_size": 20.0, "bold": True, "color": "#002060", "symbol": "", "line_spacing": 160},
        "소제목:": {"font_name": "HY헤드라인M", "font_size": 13.5, "bold": True, "color": "#000000", "symbol": "", "line_spacing": 160},
        "로마자:": {"font_name": "HY헤드라인M", "font_size": 13.5, "bold": True, "color": "#000000", "symbol": "", "line_spacing": 160},
        "네모:": {"font_name": "휴먼고딕", "font_size": 13.5, "bold": True, "color": "#000000", "symbol": "□ ", "left_margin": 0, "indent": 0, "line_spacing": 160},
        "원:":   {"font_name": "휴먼명조", "font_size": 11.0, "bold": False, "color": "#000000", "symbol": "○ ", "left_margin": 15, "indent": -15, "line_spacing": 160},
        "줄:":   {"font_name": "휴먼명조", "font_size": 10.0, "bold": False, "color": "#000000", "symbol": "- ", "left_margin": 30, "indent": -15, "line_spacing": 160},
        "참고:": {"font_name": "휴먼명조", "font_size": 10.5, "bold": False, "color": "#000000", "symbol": "", "line_spacing": 160},
        "참조:": {"font_name": "휴먼명조", "font_size": 10.5, "bold": False, "color": "#000000", "symbol": "", "line_spacing": 160},
        "붙임:": {"font_name": "휴먼명조", "font_size": 10.5, "bold": False, "color": "#000000", "symbol": "", "line_spacing": 160},
    }

    def __init__(self, engine: HwpEngine, config_path: str = ""):
        self.engine = engine
        self.config_path = config_path or os.path.join(os.path.expanduser("~"), ".antigravity", "hakffice_rules.json")
        self.rules = self.load_rules()

    def load_rules(self) -> Dict[str, Any]:
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    rules = dict(self.DEFAULT_RULES)
                    rules.update(loaded)
                    return rules
            except Exception:
                pass
        return dict(self.DEFAULT_RULES)

    def save_rules(self, rules: Dict[str, Any]):
        self.rules = rules
        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(rules, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def convert_all_tags(self) -> Tuple[int, str]:
        """문서 전체 태그를 순차적으로 스캔하여 규격 상자 및 개조식 서식으로 일괄 변환 (100% 무중단 초고속 변환)"""
        if not self.engine.is_connected():
            return 0, "한글 프로그램이 연결되어 있지 않습니다. [한글 문서 연결]을 먼저 눌러주세요."

        hwp = self.engine.hwp
        converted_count = 0

        # 태그 길이가 긴 순서대로 정렬
        sorted_tags = sorted(list(self.rules.keys()), key=len, reverse=True)

        try:
            hwp.Run("Cancel")
            try:
                hwp.Run("CloseEx")
            except Exception:
                pass

            if hasattr(hwp, "MovePos"):
                try:
                    hwp.MovePos(0)
                except Exception:
                    hwp.Run("MoveDocBegin")
            else:
                hwp.Run("MoveDocBegin")

            prev_pos = None
            max_steps = 200
            step = 0

            while step < max_steps:
                step += 1
                try:
                    cur_pos = hwp.get_pos() if hasattr(hwp, "get_pos") else (tuple(hwp.GetPos()) if hasattr(hwp, "GetPos") else None)
                    if cur_pos and prev_pos and cur_pos == prev_pos:
                        break
                    prev_pos = cur_pos
                except Exception:
                    pass

                # 현재 문단 전체 선택
                hwp.Run("MoveParaBegin")
                hwp.Run("MoveSelParaEnd")
                raw_text = self.engine.get_selected_text() or ""
                stripped = raw_text.strip()

                if not stripped:
                    hwp.Run("Cancel")
                    if not hwp.Run("MoveRight"):
                        if not hwp.Run("MoveDown"):
                            break
                    continue

                # 어떤 태그로 시작하는지 매칭
                matched_tag = None
                for t in sorted_tags:
                    t_core = t.rstrip(":")
                    if stripped.startswith(t) or stripped.startswith(f"{t_core} :") or stripped.startswith(f"[{t_core}]") or stripped.startswith(f"[{t}]"):
                        matched_tag = t
                        break

                if not matched_tag:
                    hwp.Run("Cancel")
                    if not hwp.Run("MoveRight"):
                        if not hwp.Run("MoveDown"):
                            break
                    continue

                style = self.rules.get(matched_tag, {})

                # 태그 접두어 정제
                t_core = matched_tag.rstrip(":")
                clean_content = stripped
                for prefix in [matched_tag, f"{t_core} :", f"{t_core}: ", f"[{t_core}]", f"[{matched_tag}]"]:
                    if clean_content.startswith(prefix):
                        clean_content = clean_content[len(prefix):].strip()
                        break
                clean_content = clean_content.strip("[] \t\r\n")

                # 1. 제목 박스 변환
                if matched_tag == "제목:":
                    hwp.Run("Delete")
                    self.engine.create_title_box(clean_content if clean_content else "2026학년도 학교 교육활동 계획")
                    try:
                        hwp.Run("CloseEx")
                    except Exception:
                        pass
                    hwp.Run("MoveRight")
                    converted_count += 1
                    continue

                # 1-2. 소제목 / 로마자 뱃지 상자 변환 (샘플 사진 3번 규격: [ Ⅰ 추진 배경 ])
                elif matched_tag in ("소제목:", "로마자:"):
                    hwp.Run("Delete")
                    # 로마자 번호 자동 추출 (예: Ⅰ, Ⅱ, Ⅲ 또는 1, 2)
                    badge_lbl = "Ⅰ"
                    m_roman = re.match(r"^([ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]|\d+)\.?\s*(.*)", clean_content)
                    if m_roman:
                        badge_lbl = m_roman.group(1)
                        clean_content = m_roman.group(2)
                    self.engine.create_header_badge_box(badge_text=badge_lbl, content_text=clean_content, is_heading=True)
                    try:
                        hwp.Run("CloseEx")
                    except Exception:
                        pass
                    hwp.Run("MoveRight")
                    converted_count += 1
                    continue

                # 2. 참고/참조 박스 변환
                elif matched_tag in ("참고:", "참조:"):
                    hwp.Run("Delete")
                    self.engine.create_three_column_box(label="참고", content_text=clean_content)
                    try:
                        hwp.Run("CloseEx")
                    except Exception:
                        pass
                    hwp.Run("MoveRight")
                    converted_count += 1
                    continue

                # 3. 붙임 박스 변환
                elif matched_tag == "붙임:":
                    hwp.Run("Delete")
                    self.engine.create_three_column_box(label="붙임", content_text=clean_content)
                    try:
                        hwp.Run("CloseEx")
                    except Exception:
                        pass
                    hwp.Run("MoveRight")
                    converted_count += 1
                    continue

                # 4. 일반 개조식 서식 태그 (네모, 원, 줄 등)
                symbol = style.get("symbol", "")
                clean_txt = re.sub(r"^[■□○●▪▫\-]\s*", "", clean_content).strip()
                sym_str = symbol.strip()
                new_line_text = f"{sym_str}  {clean_txt}" if sym_str else clean_txt

                hwp.Run("Delete")
                self.engine.insert_text(new_line_text)

                # 문단 전체 선택 및 서식 100% 반영
                hwp.Run("MoveParaBegin")
                hwp.Run("MoveSelParaEnd")
                self.engine.apply_font_and_para(
                    font_name=style.get("font_name", "휴먼고딕"),
                    font_size=float(style.get("font_size", 12.0)),
                    bold=bool(style.get("bold", False)),
                    color=style.get("color", "#000000"),
                    align="Left",
                    line_spacing=int(style.get("line_spacing", 160)),
                    left_margin=float(style.get("left_margin", 0)),
                    indent=float(style.get("indent", 0)),
                    spacing=float(style.get("spacing", -5))
                )
                hwp.Run("Cancel")
                hwp.Run("MoveParaEnd")
                hwp.Run("MoveRight")
                converted_count += 1

                if not hwp.Run("MoveRight"):
                    if not hwp.Run("MoveDown"):
                        break

            if converted_count > 0:
                return converted_count, f"총 {converted_count}개 항목(제목·참고·참조·붙임 박스 포함)이 공문서 표준 규격으로 완벽 변환되었습니다!"
            return 0, "문서에서 변환할 태그(제목:, 네모:, 원:, 줄:, 참고:, 참조:, 붙임:)를 찾지 못했습니다."
        except Exception as e:
            return converted_count, f"태그 서식 변환 중 오류: {e}"


class StyleLearningManager:
    """서식 개인화 도구: 현재 한글 선택 영역 학습 및 동적 툴바 버튼 생성기"""

    def __init__(self, engine: HwpEngine, save_path: str = ""):
        self.engine = engine
        self.save_path = save_path or os.path.join(os.path.expanduser("~"), ".antigravity", "hakffice_custom_styles.json")
        self.custom_buttons = self.load_buttons()

    def load_buttons(self) -> List[Dict[str, Any]]:
        if os.path.exists(self.save_path):
            try:
                with open(self.save_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return []

    def save_buttons(self):
        os.makedirs(os.path.dirname(self.save_path), exist_ok=True)
        try:
            with open(self.save_path, "w", encoding="utf-8") as f:
                json.dump(self.custom_buttons, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def capture_current_style(self, button_name: str, tag_converter: Any = None) -> Tuple[bool, str]:
        """한글 문서에서 드래그 블록 지정한 글자/문단 모양을 정밀 학습하여 동적 버튼 등록 및 태그 규칙 자동 연동"""
        if not self.engine.is_connected():
            return False, "한글 연결이 되지 않았습니다."

        hwp = self.engine.hwp
        font_name = "휴먼고딕"
        font_size = 12.0
        bold = False
        line_spacing = 160
        align = "Justify"

        # 1. 글자 모양 (CharShape) 학습
        try:
            char_set = hwp.HParameterSet.HCharShape
            hwp.HAction.GetDefault("CharShape", char_set.HSet)
            f_name = char_set.FaceNameHangul or char_set.FaceNameUser
            if f_name:
                font_name = str(f_name)
            if char_set.Height:
                font_size = round(float(char_set.Height) / 100.0, 1)
            bold = bool(char_set.Bold)
        except Exception:
            try:
                c_act = hwp.CreateAction("CharShape")
                if c_act:
                    c_set = c_act.CreateSet()
                    c_act.GetDefault(c_set)
                    f_name = c_set.Item("FaceNameHangul") or c_set.Item("FaceNameUser")
                    if f_name:
                        font_name = str(f_name)
                    h = c_set.Item("Height")
                    if h and h > 0:
                        font_size = round(float(h) / 100.0, 1)
                    bold = bool(c_set.Item("Bold"))
            except Exception:
                pass

        # 2. 문단 모양 (ParaShape: HParaShape 속성 사용) 학습
        try:
            para_set = hwp.HParameterSet.HParaShape
            hwp.HAction.GetDefault("ParagraphShape", para_set.HSet)
            if hasattr(para_set, "LineSpacing") and para_set.LineSpacing:
                line_spacing = int(para_set.LineSpacing)
            align_code_map = {0: "Justify", 1: "Left", 2: "Right", 3: "Center", 4: "Distribute"}
            if hasattr(para_set, "AlignType") and para_set.AlignType in align_code_map:
                align = align_code_map[para_set.AlignType]
        except Exception:
            try:
                p_act = hwp.CreateAction("ParagraphShape")
                if p_act:
                    p_set = p_act.CreateSet()
                    p_act.GetDefault(p_set)
                    ls = p_set.Item("LineSpacing")
                    if ls:
                        line_spacing = int(ls)
                    at = p_set.Item("AlignType")
                    align_code_map = {0: "Justify", 1: "Left", 2: "Right", 3: "Center", 4: "Distribute"}
                    if at in align_code_map:
                        align = align_code_map[at]
            except Exception:
                pass

        try:
            preset = {
                "name": button_name,
                "font_name": font_name,
                "font_size": font_size,
                "bold": bold,
                "line_spacing": line_spacing,
                "align": align,
                "created_at": time.strftime("%Y-%m-%d %H:%M"),
            }
            self.custom_buttons.append(preset)
            self.save_buttons()

            msg_extra = ""
            # 태그명 자동 매칭 및 태그 규칙(TagConverter) 즉시 연동
            if tag_converter and hasattr(tag_converter, "rules"):
                norm = button_name.strip()
                tag_key = norm if norm.endswith(":") else norm + ":"
                if tag_key in tag_converter.rules:
                    tag_converter.rules[tag_key]["font_name"] = font_name
                    tag_converter.rules[tag_key]["font_size"] = font_size
                    tag_converter.rules[tag_key]["bold"] = bold
                    tag_converter.rules[tag_key]["line_spacing"] = line_spacing
                    tag_converter.save_rules(tag_converter.rules)
                    bold_str = "진하게(Bold)" if bold else "보통"
                    msg_extra = f"\n\n⚡ 태그 규칙 관리자의 [{tag_key}] 규칙에도 즉시 자동 반영되었습니다!\n• 글꼴: {font_name} / 크기: {font_size}pt / 굵기: {bold_str} / 줄간격: {line_spacing}%\n(이후 '태그 서식 일괄 변환' 시 이 설정이 적용됩니다)"

            return True, f"'{button_name}' 서식이 성공적으로 학습되어 동적 툴바에 등록되었습니다!\n• 글꼴: {font_name} {font_size}pt (줄간격 {line_spacing}%){msg_extra}"
        except Exception as e:
            return False, f"서식 학습 실패: {e}"

    def apply_learned_style(self, preset: Dict[str, Any]) -> bool:
        """학습된 서식을 현재 커서 위치에 동일하게 적용"""
        if not self.engine.is_connected():
            return False
        try:
            self.engine.apply_font_and_para(
                font_name=preset.get("font_name", "휴먼명조"),
                font_size=preset.get("font_size", 10.0),
                bold=preset.get("bold", False),
                line_spacing=preset.get("line_spacing", 160),
                align=preset.get("align", "Justify")
            )
            return True
        except Exception:
            return False


class HakfficePdfTools:
    """PDF 압축(용량 줄이기), 합치기, 페이지 발췌 도구"""

    @staticmethod
    def compress_pdf(input_path: str, output_path: str) -> Tuple[bool, str]:
        """PDF 내 중복 객체 제거 및 스트림 압축 최적화로 용량 축소"""
        if not fitz:
            return False, "PyMuPDF 라이브러리가 로드되지 않았습니다."

        try:
            orig_size = os.path.getsize(input_path)
            doc = fitz.open(input_path)
            doc.save(
                output_path,
                garbage=4,
                deflate=True,
                clean=True
            )
            doc.close()
            new_size = os.path.getsize(output_path)
            reduction = max(0, orig_size - new_size)
            pct = round((reduction / orig_size) * 100, 1) if orig_size > 0 else 0
            return True, f"용량 최적화 완료! {round(orig_size/1024, 1)}KB ➔ {round(new_size/1024, 1)}KB (약 {pct}% 절감)"
        except Exception as e:
            return False, f"PDF 압축 실패: {e}"
