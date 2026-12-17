# -*- coding: utf-8 -*-
"""교직 캘린더 및 일정 관리 모듈 (calendar_manager.py)
- 로컬 교직 일정 (수업, 행사, 출장, 상담 등) 관리
- NEIS 학사일정 및 구글 캘린더 통합 일정 피드 제공
"""
import json
import os
import time
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional
from dashboard_core import memo_manager

APP_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "edufine-dashboard"
CALENDAR_FILE = APP_DIR / "calendar_events.json"

get_todos = memo_manager.get_todos
add_todo = memo_manager.add_todo
toggle_todo = memo_manager.toggle_todo
delete_todo = memo_manager.delete_todo

DEFAULT_EVENTS = [
    {"id": "ev_1", "date": datetime.now().strftime("%Y-%m-%d"), "time": "09:00", "title": "아침 학급 조회 및 출결 확인", "category": "학급", "memo": "자가진단 및 결석계 확인"},
    {"id": "ev_2", "date": datetime.now().strftime("%Y-%m-%d"), "time": "15:30", "title": "교직원 협의회 및 연수", "category": "교무", "memo": "시청각실, 업무 협조"},
    {"id": "ev_3", "date": (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d"), "time": "10:00", "title": "학부모 상담 (1-1 김민준)", "category": "상담", "memo": "학습 및 진로 상담"},
]


def load_local_events() -> List[Dict[str, Any]]:
    """저장된 로컬 교직 일정 로드"""
    if not CALENDAR_FILE.exists():
        save_local_events(DEFAULT_EVENTS)
        return DEFAULT_EVENTS.copy()
    try:
        data = json.loads(CALENDAR_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        return []
    except Exception:
        return DEFAULT_EVENTS.copy()


# 호환성 별칭
load_calendar_events = load_local_events


def save_local_events(events: List[Dict[str, Any]]) -> bool:
    """일정 저장"""
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        CALENDAR_FILE.write_text(json.dumps(events, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except Exception:
        return False


def add_event(date_str: str, time_str: str, title: str, category: str = "업무", memo: str = "") -> List[Dict[str, Any]]:
    """새 일정 추가"""
    events = load_local_events()
    new_id = f"ev_{int(time.time() * 1000)}"
    events.append({
        "id": new_id,
        "date": date_str.strip(),
        "time": time_str.strip() if time_str.strip() else "종일",
        "title": title.strip(),
        "category": category.strip(),
        "memo": memo.strip(),
    })
    # 날짜 및 시간순 정렬
    events.sort(key=lambda x: (x.get("date", ""), x.get("time", "")))
    save_local_events(events)
    return events


def delete_event(event_id: str) -> List[Dict[str, Any]]:
    """일정 삭제"""
    events = [e for e in load_local_events() if e.get("id") != event_id]
    save_local_events(events)
    return events


def get_combined_schedule(google_events: List[Dict[str, str]] = None, neis_schedule: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """로컬 일정 + 구글 캘린더 일정 + NEIS 학사일정을 하나로 통합하여 반환"""
    combined = []
    
    # 1. 로컬 교직 일정
    for e in load_local_events():
        combined.append({
            "source": "교직일정",
            "date": e.get("date", ""),
            "time": e.get("time", ""),
            "title": f"[{e.get('category', '일반')}] {e.get('title', '')}",
            "memo": e.get("memo", ""),
            "id": e.get("id", ""),
            "is_local": True,
        })

    # 2. NEIS 학사일정
    if neis_schedule:
        for sc in neis_schedule:
            ymd = sc.get("ymd", "")
            if len(ymd) == 8:
                d_fmt = f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}"
            else:
                d_fmt = ymd
            combined.append({
                "source": "NEIS학사",
                "date": d_fmt,
                "time": "종일",
                "title": f"🏫 {sc.get('event_name', '')}",
                "memo": sc.get("event_content", ""),
                "id": f"neis_{ymd}",
                "is_local": False,
            })

    # 3. 구글 캘린더 일정
    if google_events:
        for ge in google_events:
            combined.append({
                "source": "Google",
                "date": ge.get("time", "").split(" ")[0] if " " in ge.get("time", "") else ge.get("time", ""),
                "time": ge.get("time", ""),
                "title": f"📅 {ge.get('summary', '')}",
                "memo": "",
                "id": ge.get("id", ""),
                "is_local": False,
            })

    # 날짜순 정렬
    combined.sort(key=lambda x: (x.get("date", ""), x.get("time", "")))
    return combined
