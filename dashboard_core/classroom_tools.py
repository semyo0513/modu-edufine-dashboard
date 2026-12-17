# -*- coding: utf-8 -*-
"""
쌤핀(SsamPin) 스타일 교직 도구 및 학급 데이터 관리 모듈 (classroom_tools.py)
- 교사 주간 시간표 (월~금, 1~7교시) 관리
- 실시간 D-Day 카운터
- 감성 컬러 포스트잇 메모
- 오늘 수업 진도 체크
- 자주 쓰는 교직 도구 (자리뽑기, 랜덤뽑기, 수업 타이머)
"""

import json
import os
import random
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional

APP_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "edufine-dashboard"
TIMETABLE_FILE = APP_DIR / "timetable_data.json"
DDAY_FILE = APP_DIR / "dday_data.json"
POSTIT_FILE = APP_DIR / "postit_data.json"
LESSON_FILE = APP_DIR / "lesson_progress.json"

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

DEFAULT_WEEKLY_TIMETABLE = {
    "월": [
        {"period": 1, "subject": "언매", "class": "3-2", "color": "pink"},
        {"period": 2, "subject": "공강", "class": "", "color": "gray"},
        {"period": 3, "subject": "언매", "class": "3-4", "color": "pink"},
        {"period": 4, "subject": "공강", "class": "", "color": "gray"},
        {"period": 5, "subject": "공강", "class": "", "color": "gray"},
        {"period": 6, "subject": "공강", "class": "", "color": "gray"},
        {"period": 7, "subject": "공강", "class": "", "color": "gray"},
    ],
    "화": [
        {"period": 1, "subject": "심국", "class": "3-1", "color": "purple"},
        {"period": 2, "subject": "공강", "class": "", "color": "gray"},
        {"period": 3, "subject": "공강", "class": "", "color": "gray"},
        {"period": 4, "subject": "심국", "class": "3-1", "color": "purple"},
        {"period": 5, "subject": "공강", "class": "", "color": "gray"},
        {"period": 6, "subject": "공강", "class": "", "color": "gray"},
        {"period": 7, "subject": "공강", "class": "", "color": "gray"},
    ],
    "수": [
        {"period": 1, "subject": "공강", "class": "", "color": "gray"},
        {"period": 2, "subject": "언매", "class": "3-3", "color": "blue"},
        {"period": 3, "subject": "공강", "class": "", "color": "gray"},
        {"period": 4, "subject": "언매", "class": "3-4", "color": "pink"},
        {"period": 5, "subject": "공강", "class": "", "color": "gray"},
        {"period": 6, "subject": "심국", "class": "3-1", "color": "purple"},
        {"period": 7, "subject": "공강", "class": "", "color": "gray"},
    ],
    "목": [
        {"period": 1, "subject": "심국", "class": "3-1", "color": "purple"},
        {"period": 2, "subject": "공강", "class": "", "color": "gray"},
        {"period": 3, "subject": "언매", "class": "3-2", "color": "pink"},
        {"period": 4, "subject": "공강", "class": "", "color": "gray"},
        {"period": 5, "subject": "언매", "class": "3-3", "color": "blue"},
        {"period": 6, "subject": "공강", "class": "", "color": "gray"},
        {"period": 7, "subject": "공강", "class": "", "color": "gray"},
    ],
    "금": [
        {"period": 1, "subject": "언매", "class": "3-2", "color": "pink"},
        {"period": 2, "subject": "언매", "class": "3-1", "color": "pink"},
        {"period": 3, "subject": "공강", "class": "", "color": "gray"},
        {"period": 4, "subject": "공강", "class": "", "color": "gray"},
        {"period": 5, "subject": "공강", "class": "", "color": "gray"},
        {"period": 6, "subject": "언매", "class": "3-4", "color": "pink"},
        {"period": 7, "subject": "공강", "class": "", "color": "gray"},
    ],
}


class TimetableManager:
    """교사 주간 시간표 관리"""

    @staticmethod
    def load_timetable() -> Dict[str, List[Dict[str, Any]]]:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        if TIMETABLE_FILE.exists():
            try:
                return json.loads(TIMETABLE_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
        return DEFAULT_WEEKLY_TIMETABLE

    @staticmethod
    def save_timetable(data: Dict[str, List[Dict[str, Any]]]):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        TIMETABLE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def get_today_lessons() -> List[Dict[str, Any]]:
        """오늘 요일의 교시별 수업 목록"""
        now = datetime.now()
        day_idx = now.weekday()  # 0: 월, 4: 금
        if day_idx < 5:
            day_kr = DAYS[day_idx]
        else:
            day_kr = "월"  # 주말이면 월요일 보여주기
        tt = TimetableManager.load_timetable()
        lessons = tt.get(day_kr, [])
        for item in lessons:
            item["time"] = PERIOD_TIMES.get(item["period"], "")
        return lessons


class DDayManager:
    """쌤핀 D-Day 관리"""

    @staticmethod
    def load_ddays() -> List[Dict[str, Any]]:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        if DDAY_FILE.exists():
            try:
                items = json.loads(DDAY_FILE.read_text(encoding="utf-8"))
                return DDayManager._recalc(items)
            except Exception:
                pass
        default_ddays = [
            {"id": "d1", "title": "1학기 기말고사", "target_date": (date.today() + timedelta(days=28)).strftime("%Y-%m-%d")},
            {"id": "d2", "title": "생활기록부 마감일", "target_date": (date.today() + timedelta(days=45)).strftime("%Y-%m-%d")},
            {"id": "d3", "title": "여름방학식", "target_date": (date.today() + timedelta(days=70)).strftime("%Y-%m-%d")},
        ]
        return DDayManager._recalc(default_ddays)

    @staticmethod
    def _recalc(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        today = date.today()
        for item in items:
            try:
                t_date = date.fromisoformat(item["target_date"])
                diff = (t_date - today).days
                if diff == 0:
                    item["dday_text"] = "D-DAY"
                    item["dday_num"] = 0
                elif diff > 0:
                    item["dday_text"] = f"D-{diff}"
                    item["dday_num"] = diff
                else:
                    item["dday_text"] = f"D+{abs(diff)}"
                    item["dday_num"] = diff
            except Exception:
                item["dday_text"] = "D-?"
                item["dday_num"] = 999
        # 마감 임박순 정렬
        items.sort(key=lambda x: (x["dday_num"] < 0, abs(x["dday_num"])))
        return items

    @staticmethod
    def save_ddays(items: List[Dict[str, Any]]):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        DDAY_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def add_dday(title: str, target_date: str) -> List[Dict[str, Any]]:
        items = DDayManager.load_ddays()
        items.append({
            "id": f"d_{int(datetime.now().timestamp())}",
            "title": title.strip(),
            "target_date": target_date.strip()
        })
        DDayManager.save_ddays(items)
        return DDayManager.load_ddays()

    @staticmethod
    def delete_dday(dday_id: str) -> List[Dict[str, Any]]:
        items = DDayManager.load_ddays()
        items = [i for i in items if i.get("id") != dday_id]
        DDayManager.save_ddays(items)
        return items


class PostItManager:
    """쌤핀 감성 컬러 포스트잇 메모 관리"""

    @staticmethod
    def load_postits() -> List[Dict[str, Any]]:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        if POSTIT_FILE.exists():
            try:
                return json.loads(POSTIT_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
        return [
            {"id": "p1", "color": "yellow", "text": "중요한 것들, 순간 떠오르는 생각들 메모하기 📝\n• 3교시 수행평가 채점\n• 공문 처리 확인", "date": datetime.now().strftime("%m/%d")},
            {"id": "p2", "color": "green", "text": "교무회의 전달사항 💡\n• 방과후 프로그램 설문 취합\n• 내일 2교시 수업 공개", "date": datetime.now().strftime("%m/%d")},
        ]

    @staticmethod
    def save_postits(items: List[Dict[str, Any]]):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        POSTIT_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def add_postit(text: str, color: str = "yellow") -> List[Dict[str, Any]]:
        items = PostItManager.load_postits()
        items.insert(0, {
            "id": f"p_{int(datetime.now().timestamp())}",
            "color": color,
            "text": text.strip(),
            "date": datetime.now().strftime("%m/%d %H:%M")
        })
        PostItManager.save_postits(items)
        return items

    @staticmethod
    def delete_postit(postit_id: str) -> List[Dict[str, Any]]:
        items = PostItManager.load_postits()
        items = [i for i in items if i.get("id") != postit_id]
        PostItManager.save_postits(items)
        return items


class LessonProgressManager:
    """학급별 & 교시별 수업 진도 및 수업 일지 관리"""

    @staticmethod
    def load_today_progress() -> Dict[str, Any]:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        today_key = date.today().strftime("%Y-%m-%d")
        data = {}
        if LESSON_FILE.exists():
            try:
                data = json.loads(LESSON_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
        return data.get(today_key, {})

    @staticmethod
    def save_period_progress(period: int, text: str, done: bool = True, class_name: str = ""):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        today_key = date.today().strftime("%Y-%m-%d")
        data = {}
        if LESSON_FILE.exists():
            try:
                data = json.loads(LESSON_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
        if today_key not in data:
            data[today_key] = {}
        data[today_key][str(period)] = {
            "text": text.strip(),
            "done": done,
            "class": class_name,
            "updated_at": datetime.now().strftime("%H:%M")
        }
        LESSON_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def save_class_lesson_progress(class_name: str, unit: str, page: str, memo: str = "", period: int = 1):
        """학급별(예: 1-7, 1-9) 고유 진도 상태 저장"""
        APP_DIR.mkdir(parents=True, exist_ok=True)
        class_file = APP_DIR / "class_lesson_progress.json"
        data = {}
        if class_file.exists():
            try:
                data = json.loads(class_file.read_text(encoding="utf-8"))
            except Exception:
                pass

        if class_name not in data:
            data[class_name] = {"history": []}

        record = {
            "date": date.today().strftime("%Y-%m-%d"),
            "time": datetime.now().strftime("%H:%M"),
            "period": period,
            "unit": unit.strip(),
            "page": page.strip(),
            "memo": memo.strip(),
        }
        data[class_name]["current"] = record
        data[class_name]["history"].insert(0, record)
        data[class_name]["history"] = data[class_name]["history"][:50]

        class_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

        # 오늘의 진도에도 자동 연동
        display_txt = f"[{unit}] {page}p" if page else unit
        if memo:
            display_txt += f" ({memo})"
        LessonProgressManager.save_period_progress(period, display_txt, done=True, class_name=class_name)

    @staticmethod
    def get_class_lesson_progress(class_name: str) -> Dict[str, Any]:
        """특정 학급의 최신 진도 및 이력 반환"""
        class_file = APP_DIR / "class_lesson_progress.json"
        if not class_file.exists():
            return {"current": {"unit": "미등록", "page": "", "memo": ""}, "history": []}
        try:
            data = json.loads(class_file.read_text(encoding="utf-8"))
            return data.get(class_name, {"current": {"unit": "미등록", "page": "", "memo": ""}, "history": []})
        except Exception:
            return {"current": {"unit": "미등록", "page": "", "memo": ""}, "history": []}


class ClassroomTools:
    """쌤핀 교직 도구: 자리뽑기, 랜덤 발표자 추첨, 타이머"""

    @staticmethod
    def arrange_seats(students: List[Dict[str, Any]], cols: int = 4, rows: int = 6, mode: str = "random") -> List[List[Optional[Dict[str, Any]]]]:
        """
        학생 무작위 자리배치
        - cols: 분단/열 수 (기본 4분단)
        - rows: 줄 수 (기본 6줄)
        - mode: 'random'(완전 무작위), 'gender_pair'(남녀 짝꿍)
        """
        pool = list(students)
        random.shuffle(pool)

        grid: List[List[Optional[Dict[str, Any]]]] = []
        for r in range(rows):
            row_cells: List[Optional[Dict[str, Any]]] = []
            for c in range(cols):
                if pool:
                    row_cells.append(pool.pop(0))
                else:
                    row_cells.append(None)
            grid.append(row_cells)
        return grid

    @staticmethod
    def pick_random_students(students: List[Dict[str, Any]], count: int = 1, exclude_ids: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """발표자 무작위 추첨 (중복 방지 옵션)"""
        candidates = [s for s in students if not exclude_ids or s.get("id") not in exclude_ids]
        if not candidates:
            candidates = list(students)
        sample_size = min(count, len(candidates))
        return random.sample(candidates, sample_size) if sample_size > 0 else []
