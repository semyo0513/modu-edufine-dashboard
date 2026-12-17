# -*- coding: utf-8 -*-
"""모두의 대시보드 - 종합적 시간표 관리 시스템 (timetable_system.py)
1. 나이스 전체 교사 주간 시간표(XLSX/CSV) 파싱 및 교사별 시간표 조회
2. 시간표(수업) 교체 시스템 (교사 간 상호 맞교환, 결·보강 승인 및 확인서 생성)
3. 협의회 시간 선정 도움 시스템 (선택된 교사들의 공통 공강 시간 자동 분석 & 추천)
4. 특별실(과학실, AI실, 미술실, 음악실, 체육관 등) 사용 신청 및 예약 현황 관리
"""

import csv
import json
import os
import re
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

APP_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "edufine-dashboard"
APP_DIR.mkdir(parents=True, exist_ok=True)

CUSTOM_TIMETABLE_FILE = APP_DIR / "custom_full_timetable.xlsx"
EXCHANGES_FILE = APP_DIR / "timetable_exchanges.json"
SPECIAL_ROOMS_FILE = APP_DIR / "special_room_bookings.json"

DAYS = ["월", "화", "수", "목", "금"]
PERIOD_TIMES = {
    1: "08:50~09:40",
    2: "09:50~10:40",
    3: "10:50~11:40",
    4: "11:50~12:40",
    5: "13:50~14:40",
    6: "14:50~15:40",
    7: "15:50~16:40",
    8: "16:50~17:40",
}

SPECIAL_ROOM_LIST = [
    "과학실 1 (물리·화학)",
    "과학실 2 (생물·지구)",
    "AI 스마트 컴퓨터실 1",
    "정보컴퓨터실 2",
    "미술실",
    "음악실",
    "가사실·조리실",
    "기술·발명실",
    "도서관 (지혜의 숲)",
    "체육관 (강당)",
    "시청각실",
]


def _detect_subject_color(sub_text: str) -> str:
    """과목명에 어울리는 색상 테마 반환"""
    if not sub_text or sub_text == "공강":
        return "gray"
    sub = sub_text.lower()
    if any(k in sub for k in ["국어", "문학", "독서", "언매", "화작"]):
        return "purple"
    if any(k in sub for k in ["수학", "미적", "기하", "확통"]):
        return "blue"
    if any(k in sub for k in ["영어", "회화"]):
        return "green"
    if any(k in sub for k in ["과학", "물리", "화학", "생물", "지구", "정보", "컴퓨터", "ai", "피지컬"]):
        return "cyan"
    if any(k in sub for k in ["사회", "역사", "도덕", "윤리", "지리", "경제"]):
        return "yellow"
    if any(k in sub for k in ["체육", "스포츠", "운동"]):
        return "orange"
    if any(k in sub for k in ["음악", "미술", "예술"]):
        return "pink"
    return "purple"


class TimetableSystem:
    """나이스 전교사 시간표 데이터 파싱 및 교직 종합 시간표 관리 엔진"""

    _instance = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, excel_path: Optional[str] = None):
        if getattr(self, "_initialized", False):
            return
        self._initialized = True
        self.default_template_path = Path(__file__).resolve().parent.parent / "templates" / "전체_교사_시간표.xlsx"
        self.excel_path = excel_path or (
            str(CUSTOM_TIMETABLE_FILE) if CUSTOM_TIMETABLE_FILE.exists() else str(self.default_template_path)
        )
        self.teachers_data: Dict[str, Dict[str, Any]] = {}
        self.teacher_list: List[Dict[str, str]] = []
        self.load_timetable_file(self.excel_path)

    def load_timetable_file(self, filepath: str) -> bool:
        """엑셀(.xlsx) 또는 CSV 파일로부터 나이스 전교사 주간 시간표 파싱"""
        fpath = Path(filepath)
        if not fpath.exists():
            return False

        try:
            if fpath.suffix.lower() == ".xlsx":
                return self._parse_xlsx(fpath)
            elif fpath.suffix.lower() == ".csv":
                return self._parse_csv(fpath)
            return False
        except Exception as e:
            print(f"[TimetableSystem] Parse error: {e}")
            return False

    def _parse_xlsx(self, fpath: Path) -> bool:
        import openpyxl

        wb = openpyxl.load_workbook(str(fpath), data_only=True)
        sheet = wb.active

        teachers: Dict[str, Dict[str, Any]] = {}
        t_list: List[Dict[str, str]] = []

        # Row 5/6: Header, Row 7~: Teacher data
        # Col 2: 순번, Col 3: 교사성명 (id(이름))
        # Col 4~11: 월 1~8, 12~19: 화 1~8, 20~27: 수 1~8, 28~35: 목 1~8, 36~43: 금 1~8
        for r in range(7, sheet.max_row + 1):
            raw_name = sheet.cell(r, 3).value
            if not raw_name:
                continue
            raw_name = str(raw_name).strip()
            if not raw_name or raw_name == "None":
                continue

            match = re.match(r"([a-zA-Z0-9_]+)\(([^)]+)\)", raw_name)
            if match:
                t_id, t_name = match.group(1), match.group(2)
            else:
                t_id, t_name = raw_name, raw_name

            weekly: Dict[str, List[Dict[str, Any]]] = {d: [] for d in DAYS}

            # 월~금 (5 days, 8 periods each)
            day_starts = [4, 12, 20, 28, 36]
            for day_idx, d_name in enumerate(DAYS):
                start_c = day_starts[day_idx]
                for p in range(1, 9):
                    c_idx = start_c + (p - 1)
                    val = sheet.cell(r, c_idx).value
                    val_str = str(val).strip() if val is not None else ""
                    if val_str == "None":
                        val_str = ""

                    if val_str:
                        # e.g. "1학년 도덕(9)", "2학년 피지컬컴퓨팅(3)"
                        sub, cls_name = self._parse_cell_subject(val_str)
                        color = _detect_subject_color(sub)
                    else:
                        sub, cls_name = "공강", ""
                        color = "gray"

                    weekly[d_name].append({
                        "period": p,
                        "raw": val_str,
                        "subject": sub,
                        "class": cls_name,
                        "color": color,
                        "time": PERIOD_TIMES.get(p, ""),
                    })

            record = {
                "id": t_id,
                "name": t_name,
                "raw_name": raw_name,
                "weekly": weekly,
            }
            teachers[t_name] = record
            teachers[t_id] = record
            t_list.append({
                "id": t_id,
                "name": t_name,
                "display": f"{t_name} ({t_id})",
                "raw": raw_name,
            })

        if teachers:
            self.teachers_data = teachers
            self.teacher_list = sorted(t_list, key=lambda x: x["name"])
            return True
        return False

    def _parse_csv(self, fpath: Path) -> bool:
        encodings = ["utf-8-sig", "cp949", "euc-kr"]
        for enc in encodings:
            try:
                with open(fpath, "r", encoding=enc) as f:
                    reader = list(csv.reader(f))
                if len(reader) >= 7:
                    # Parse similar to xlsx
                    teachers = {}
                    t_list = []
                    for row in reader[6:]:
                        if len(row) < 4:
                            continue
                        raw_name = row[2].strip() if len(row) > 2 else ""
                        if not raw_name:
                            continue
                        match = re.match(r"([a-zA-Z0-9_]+)\(([^)]+)\)", raw_name)
                        if match:
                            t_id, t_name = match.group(1), match.group(2)
                        else:
                            t_id, t_name = raw_name, raw_name

                        weekly = {d: [] for d in DAYS}
                        day_starts = [3, 11, 19, 27, 35]
                        for day_idx, d_name in enumerate(DAYS):
                            st = day_starts[day_idx]
                            for p in range(1, 9):
                                c_idx = st + (p - 1)
                                val_str = row[c_idx].strip() if c_idx < len(row) else ""
                                if val_str:
                                    sub, cls_name = self._parse_cell_subject(val_str)
                                    color = _detect_subject_color(sub)
                                else:
                                    sub, cls_name = "공강", ""
                                    color = "gray"
                                weekly[d_name].append({
                                    "period": p,
                                    "raw": val_str,
                                    "subject": sub,
                                    "class": cls_name,
                                    "color": color,
                                    "time": PERIOD_TIMES.get(p, ""),
                                })
                        rec = {"id": t_id, "name": t_name, "raw_name": raw_name, "weekly": weekly}
                        teachers[t_name] = rec
                        teachers[t_id] = rec
                        t_list.append({"id": t_id, "name": t_name, "display": f"{t_name} ({t_id})", "raw": raw_name})
                    if teachers:
                        self.teachers_data = teachers
                        self.teacher_list = sorted(t_list, key=lambda x: x["name"])
                        return True
            except Exception:
                continue
        return False

    @staticmethod
    def _parse_cell_subject(text: str) -> Tuple[str, str]:
        """셀 텍스트에서 과목명과 학급 분리 (예: '1학년 동아리활동(7), 1학년 국어(2)' -> ('국어', '1-7'))"""
        items = [s.strip() for s in text.split(",") if s.strip()]
        if not items:
            return text, ""

        parsed = []
        for item in items:
            m = re.match(r"(\d+)학년\s*([^(]+)(?:\((\d+)\))?", item)
            if m:
                grade = m.group(1)
                sub = m.group(2).strip()
                c_num = m.group(3)
                cls_str = f"{grade}-{c_num}" if c_num else f"{grade}학년"
                parsed.append((sub, cls_str, grade, c_num))
            else:
                parsed.append((item, "", "", ""))

        if len(parsed) == 1:
            return parsed[0][0], parsed[0][1]

        # Multi-item cell: 정규 교과목 우선 인식 (동아리활동/자율활동보다 교과목 우선)
        regular_subs = ["국어", "문학", "독서", "수학", "영어", "과학", "사회", "역사", "도덕", "음악", "미술", "체육", "기술·가정", "피지컬컴퓨팅", "한문", "정보"]
        best_sub = None
        best_cls = parsed[0][1]

        for sub, cls_str, g, c in parsed:
            if any(reg in sub for reg in regular_subs):
                best_sub = sub
                break

        if not best_sub:
            best_sub = parsed[0][0]

        for sub, cls_str, g, c in parsed:
            if c and not best_cls:
                best_cls = cls_str

        return best_sub, best_cls

    def get_all_teacher_names(self) -> List[str]:
        """등록된 전교사 이름 목록 반환"""
        return [t["name"] for t in self.teacher_list]

    def get_teacher_display_list(self) -> List[str]:
        """Combobox 표시용 문자열 목록 반환 ('박창순 (semyo0513)')"""
        return [t["display"] for t in self.teacher_list]

    def get_teacher_weekly(self, teacher_identifier: str) -> Dict[str, List[Dict[str, Any]]]:
        """특정 교사의 주간 1~8교시 시간표 반환 (이름 또는 ID 지원)"""
        clean = teacher_identifier.split("(")[0].strip()
        if clean in self.teachers_data:
            return self.teachers_data[clean]["weekly"]
        # Match by name or ID
        for k, v in self.teachers_data.items():
            if clean in k or clean == v["id"] or clean == v["name"]:
                return v["weekly"]
        # Fallback to default
        return self._generate_empty_weekly()

    def get_teacher_today(self, teacher_identifier: str, weekday_idx: Optional[int] = None) -> List[Dict[str, Any]]:
        """특정 교사의 오늘 1~8교시 시간표 반환"""
        if weekday_idx is None:
            weekday_idx = datetime.now().weekday()
        if weekday_idx < 0 or weekday_idx >= len(DAYS):
            return []
        day_name = DAYS[weekday_idx]
        weekly = self.get_teacher_weekly(teacher_identifier)
        return weekly.get(day_name, [])

    def _generate_empty_weekly(self) -> Dict[str, List[Dict[str, Any]]]:
        res = {}
        for d in DAYS:
            res[d] = [
                {"period": p, "raw": "", "subject": "공강", "class": "", "color": "gray", "time": PERIOD_TIMES.get(p, "")}
                for p in range(1, 9)
            ]
        return res

    # =========================================================================
    # 2. 시간표(수업) 교체 시스템 (Timetable Exchange)
    # =========================================================================
    def request_timetable_swap(
        self,
        teacher_a: str,
        day_a: str,
        period_a: int,
        teacher_b: str,
        day_b: str,
        period_b: int,
        reason: str = "출장 및 공무",
    ) -> Dict[str, Any]:
        """교사 A의 (요일A, 교시A)와 교사 B의 (요일B, 교시B) 맞교환/대강 신청 및 충돌 검사"""
        weekly_a = self.get_teacher_weekly(teacher_a)
        weekly_b = self.get_teacher_weekly(teacher_b)

        lesson_a = next((x for x in weekly_a.get(day_a, []) if x["period"] == period_a), None)
        lesson_b = next((x for x in weekly_b.get(day_b, []) if x["period"] == period_b), None)

        # 충돌 검사 1: 교사 A가 변경될 시간(day_b, period_b)에 이미 다른 수업이 있는가?
        conflict_a = next((x for x in weekly_a.get(day_b, []) if x["period"] == period_b), None)
        is_a_conflict = conflict_a and conflict_a["subject"] != "공강" and not (day_a == day_b and period_a == period_b)

        # 충돌 검사 2: 교사 B가 변경될 시간(day_a, period_a)에 이미 다른 수업이 있는가?
        conflict_b = next((x for x in weekly_b.get(day_a, []) if x["period"] == period_a), None)
        is_b_conflict = conflict_b and conflict_b["subject"] != "공강" and not (day_a == day_b and period_a == period_b)

        warnings = []
        if is_a_conflict:
            warnings.append(f"⚠️ {teacher_a} 선생님이 {day_b} {period_b}교시에 이미 '{conflict_a['subject']}' 수업이 있습니다.")
        if is_b_conflict:
            warnings.append(f"⚠️ {teacher_b} 선생님이 {day_a} {period_a}교시에 이미 '{conflict_b['subject']}' 수업이 있습니다.")

        record = {
            "id": f"EXG-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "teacher_a": teacher_a,
            "day_a": day_a,
            "period_a": period_a,
            "subject_a": lesson_a["subject"] if lesson_a else "수업",
            "class_a": lesson_a.get("class", "") if lesson_a else "",
            "teacher_b": teacher_b,
            "day_b": day_b,
            "period_b": period_b,
            "subject_b": lesson_b["subject"] if lesson_b else "수업",
            "class_b": lesson_b.get("class", "") if lesson_b else "",
            "reason": reason,
            "status": "승인대기",
            "warnings": warnings,
        }

        self._save_exchange_record(record)
        return {"success": True, "record": record, "has_conflict": len(warnings) > 0, "warnings": warnings}

    def _save_exchange_record(self, record: Dict[str, Any]):
        try:
            records = self.get_exchange_history()
            records.insert(0, record)
            with open(EXCHANGES_FILE, "w", encoding="utf-8") as f:
                json.dump(records[:100], f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[TimetableSystem] save exchange error: {e}")

    def get_exchange_history(self) -> List[Dict[str, Any]]:
        if not EXCHANGES_FILE.exists():
            return []
        try:
            with open(EXCHANGES_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    # =========================================================================
    # 3. 협의회 시간 선정 도움 시스템 (공통 공강 자동 분석 및 추천)
    # =========================================================================
    def find_common_free_periods(self, selected_teachers: List[str]) -> List[Dict[str, Any]]:
        """선택된 교사들의 월~금 1~8교시 중 공통 공강 시간을 계산하여 최적 순서로 정렬 추천"""
        if not selected_teachers:
            return []

        clean_names = [t.split("(")[0].strip() for t in selected_teachers]
        total_teachers = len(clean_names)

        results = []

        for d in DAYS:
            for p in range(1, 9):
                free_teachers = []
                busy_teachers = []

                for t_name in clean_names:
                    weekly = self.get_teacher_weekly(t_name)
                    day_lessons = weekly.get(d, [])
                    lesson = next((x for x in day_lessons if x["period"] == p), None)
                    if not lesson or lesson["subject"] == "공강" or not lesson["subject"]:
                        free_teachers.append(t_name)
                    else:
                        busy_teachers.append(f"{t_name}({lesson['subject']})")

                free_count = len(free_teachers)
                is_all_free = (free_count == total_teachers)

                results.append({
                    "day": d,
                    "period": p,
                    "time": PERIOD_TIMES.get(p, ""),
                    "free_count": free_count,
                    "total_count": total_teachers,
                    "is_all_free": is_all_free,
                    "free_teachers": free_teachers,
                    "busy_teachers": busy_teachers,
                    "score": free_count / total_teachers,
                })

        # 공강 교사 수 많은 순, 그 다음 요일/교시 순 정렬
        results.sort(key=lambda x: (-x["free_count"], DAYS.index(x["day"]), x["period"]))
        return results

    # =========================================================================
    # 3-1. 출장·결강 시 최적 수업 교체 대안 로직 제안 엔진 (신규)
    # =========================================================================
    def suggest_swap_alternatives(
        self,
        teacher_name: str,
        absent_day: str,
        absent_periods: List[int],
    ) -> List[Dict[str, Any]]:
        """출장 등으로 결강이 발생할 때, 최적의 수업 교체 및 결보강 대안 로직 분석 제안"""
        clean_my_name = teacher_name.split("(")[0].strip()
        my_weekly = self.get_teacher_weekly(clean_my_name)
        day_lessons = my_weekly.get(absent_day, [])

        # 내 전체 공강 시간대 파악: {day: [periods...]}
        my_free_slots = {}
        for d in DAYS:
            my_free_slots[d] = [
                x["period"] for x in my_weekly.get(d, [])
                if not x.get("subject") or x.get("subject") == "공강"
            ]

        results = []

        for p in absent_periods:
            lesson = next((x for x in day_lessons if x["period"] == p), None)
            sub = lesson["subject"] if lesson else "수업"
            cls_name = lesson.get("class", "") if lesson else ""

            entry = {
                "period": p,
                "day": absent_day,
                "time": PERIOD_TIMES.get(p, ""),
                "subject": sub,
                "class": cls_name,
                "same_day_swaps": [],   # 1순위: 당일 맞교환
                "cross_day_swaps": [],  # 2순위: 요일 간 맞교환
                "substitute_candidates": [], # 3순위: 보강 후보
            }

            # 1 & 2순위: 동일 학급에 들어오는 타 교과 교사 탐색
            for t_item in self.teacher_list:
                t_name = t_item["name"]
                if t_name == clean_my_name:
                    continue
                other_weekly = self.get_teacher_weekly(t_name)
                other_day_lessons = other_weekly.get(absent_day, [])

                # 당일 맞교환 검사 (1순위)
                for ot_l in other_day_lessons:
                    ot_p = ot_l["period"]
                    ot_cls = ot_l.get("class", "")
                    ot_sub = ot_l.get("subject", "")
                    if ot_sub and ot_sub != "공강" and cls_name and ot_cls == cls_name:
                        # 내가 그 시간에 공강인가?
                        if ot_p in my_free_slots.get(absent_day, []):
                            entry["same_day_swaps"].append({
                                "teacher": t_name,
                                "target_period": ot_p,
                                "target_time": PERIOD_TIMES.get(ot_p, ""),
                                "target_subject": ot_sub,
                                "type": "당일 맞교환",
                                "desc": f"당일 {ot_p}교시({PERIOD_TIMES.get(ot_p, '')}) {t_name}T({ot_sub}) ↔ {p}교시 내 수업 맞교환",
                            })

                # 요일 간 맞교환 검사 (2순위)
                for ot_day in DAYS:
                    if ot_day == absent_day:
                        continue
                    for ot_l in other_weekly.get(ot_day, []):
                        ot_p = ot_l["period"]
                        ot_cls = ot_l.get("class", "")
                        ot_sub = ot_l.get("subject", "")
                        if ot_sub and ot_sub != "공강" and cls_name and ot_cls == cls_name:
                            # 상대방이 결강일(absent_day) p교시에 공강인가?
                            other_free_at_absent_p = any(
                                x["period"] == p and (not x.get("subject") or x.get("subject") == "공강")
                                for x in other_day_lessons
                            )
                            # 나도 ot_day ot_p에 공강인가?
                            my_free_at_target = ot_p in my_free_slots.get(ot_day, [])

                            if other_free_at_absent_p and my_free_at_target:
                                entry["cross_day_swaps"].append({
                                    "teacher": t_name,
                                    "target_day": ot_day,
                                    "target_period": ot_p,
                                    "target_time": PERIOD_TIMES.get(ot_p, ""),
                                    "target_subject": ot_sub,
                                    "type": "요일 간 맞교환",
                                    "desc": f"{ot_day}요일 {ot_p}교시({PERIOD_TIMES.get(ot_p, '')}) {t_name}T({ot_sub}) ↔ {absent_day}요일 {p}교시 내 수업 맞교환",
                                })

                # 보강 후보 (3순위: 결강일 p교시에 공강인 교사)
                is_free_in_absent_p = any(
                    x["period"] == p and (not x.get("subject") or x.get("subject") == "공강")
                    for x in other_day_lessons
                )
                if is_free_in_absent_p:
                    entry["substitute_candidates"].append(t_name)

            results.append(entry)

        return results

    # =========================================================================
    # 4. 특별실 사용 신청 및 예약 현황 관리 (Special Room Booking)
    # =========================================================================
    def get_special_room_bookings(self) -> List[Dict[str, Any]]:
        if not SPECIAL_ROOMS_FILE.exists():
            return []
        try:
            with open(SPECIAL_ROOMS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    def book_special_room(
        self,
        room_name: str,
        book_date: str,
        period: int,
        teacher: str,
        class_name: str,
        purpose: str,
    ) -> Dict[str, Any]:
        """특별실 예약 신청 (중복 예약 충돌 방지)"""
        bookings = self.get_special_room_bookings()

        # 중복 체크
        for b in bookings:
            if b["room"] == room_name and b["date"] == book_date and b["period"] == period:
                return {
                    "success": False,
                    "message": f"이미 해당 일시({book_date} {period}교시)에 {b['teacher']} 선생님({b['purpose']})의 예약이 존재합니다.",
                    "existing": b,
                }

        new_booking = {
            "id": f"ROOM-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "room": room_name,
            "date": book_date,
            "period": period,
            "time": PERIOD_TIMES.get(period, ""),
            "teacher": teacher,
            "class_name": class_name,
            "purpose": purpose,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        bookings.append(new_booking)

        try:
            with open(SPECIAL_ROOMS_FILE, "w", encoding="utf-8") as f:
                json.dump(bookings, f, ensure_ascii=False, indent=2)
            return {"success": True, "message": "특별실 예약이 정상 등록되었습니다.", "booking": new_booking}
        except Exception as e:
            return {"success": False, "message": f"예약 저장 실패: {e}"}

    def cancel_special_room_booking(self, booking_id: str) -> bool:
        bookings = self.get_special_room_bookings()
        filtered = [b for b in bookings if b.get("id") != booking_id]
        if len(filtered) != len(bookings):
            try:
                with open(SPECIAL_ROOMS_FILE, "w", encoding="utf-8") as f:
                    json.dump(filtered, f, ensure_ascii=False, indent=2)
                return True
            except Exception:
                return False
        return False

    def get_room_bookings_for_date(self, target_date: str, room_name: Optional[str] = None) -> List[Dict[str, Any]]:
        bookings = self.get_special_room_bookings()
        res = [b for b in bookings if b["date"] == target_date]
        if room_name:
            res = [b for b in res if b["room"] == room_name]
        res.sort(key=lambda x: x["period"])
        return res


def get_timetable_system() -> TimetableSystem:
    """전역 시간표 시스템 싱글톤 반환"""
    return TimetableSystem()
