# -*- coding: utf-8 -*-
"""메모 및 할 일 관리 모듈 (memo_manager.py)
- 포스트잇 빠른 메모 및 Todo 체크리스트 로컬 저장/관리
"""
import json
import os
import time
from pathlib import Path
from typing import List, Dict, Any

APP_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "edufine-dashboard"
MEMOS_FILE = APP_DIR / "memos.json"

DEFAULT_DATA = {
    "quick_memo": "• 3교시 1-1반 국어 수업 (교과서 45p 학습지 지참)\n• 15:30 부서 교직원 협의회\n• 주간 결재 문서 확인하기",
    "todos": [
        {"id": 1, "text": "에듀파인 지출 품의 결재 확인", "done": False, "date": ""},
        {"id": 2, "text": "나이스 학생 출결 일마감", "done": False, "date": ""},
        {"id": 3, "text": "수행평가 채점 기준표 기안 올리기", "done": False, "date": ""},
        {"id": 4, "text": "학부모 상담 일지 정리", "done": True, "date": "10-30"},
    ]
}


def load_memo_data() -> Dict[str, Any]:
    if not MEMOS_FILE.exists():
        data = DEFAULT_DATA.copy()
        data["notes"] = [
            {
                "id": f"note_{int(time.time()*1000)}_1",
                "title": "3교시 국어 수업 준비",
                "content": "• 3교시 1-1반 국어 수업 (교과서 45p 학습지 지참)\n#수업 #국어 #학습지",
                "date": time.strftime("%Y-%m-%d %H:%M")
            },
            {
                "id": f"note_{int(time.time()*1000)}_2",
                "title": "부서 교직원 협의회",
                "content": "• 15:30 부서 교직원 협의회 회의실 참석\n#행정 #회의",
                "date": time.strftime("%Y-%m-%d %H:%M")
            },
            {
                "id": f"note_{int(time.time()*1000)}_3",
                "title": "주간 결재 문서 확인",
                "content": "• 주간 결재 문서 확인 및 품의 결재 올림\n#에듀파인 #결재",
                "date": time.strftime("%Y-%m-%d %H:%M")
            }
        ]
        return data

    try:
        data = json.loads(MEMOS_FILE.read_text(encoding="utf-8"))
        if "quick_memo" not in data:
            data["quick_memo"] = ""
        if "todos" not in data:
            data["todos"] = []
        if "notes" not in data or not isinstance(data["notes"], list):
            data["notes"] = []
            qm = data.get("quick_memo", "")
            if qm:
                lines = [l.strip("•- \t") for l in qm.split("\n") if l.strip("•- \t")]
                for idx, line in enumerate(lines, 1):
                    data["notes"].append({
                        "id": f"note_{int(time.time()*1000)}_{idx}",
                        "title": line.split()[0] if line else f"메모 {idx}",
                        "content": line,
                        "date": time.strftime("%Y-%m-%d %H:%M")
                    })
        return data
    except Exception:
        return DEFAULT_DATA.copy()


def save_memo_data(data: Dict[str, Any]) -> bool:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        MEMOS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except Exception:
        return False


def update_quick_memo(text: str) -> bool:
    data = load_memo_data()
    data["quick_memo"] = text
    return save_memo_data(data)


def add_todo(text: str) -> List[Dict[str, Any]]:
    if not text.strip():
        return load_memo_data().get("todos", [])
    data = load_memo_data()
    todos = data.get("todos", [])
    new_id = max([t.get("id", 0) for t in todos], default=0) + 1
    todos.append({
        "id": new_id,
        "text": text.strip(),
        "done": False,
        "date": time.strftime("%m-%d")
    })
    data["todos"] = todos
    save_memo_data(data)
    return todos


def toggle_todo(todo_id: int) -> List[Dict[str, Any]]:
    data = load_memo_data()
    todos = data.get("todos", [])
    for t in todos:
        if t.get("id") == todo_id:
            t["done"] = not t.get("done", False)
            break
    data["todos"] = todos
    save_memo_data(data)
    return todos


def delete_todo(todo_id: int) -> List[Dict[str, Any]]:
    data = load_memo_data()
    todos = [t for t in data.get("todos", []) if t.get("id") != todo_id]
    data["todos"] = todos
    save_memo_data(data)
    return todos


def get_todos() -> List[Dict[str, Any]]:
    """전체 할 일 목록 반환"""
    data = load_memo_data()
    return data.get("todos", [])


def get_all_memos() -> List[Dict[str, Any]]:
    """옵시디언 지식 그래프용 전체 메모 및 노트 목록 반환"""
    data = load_memo_data()
    return data.get("notes", [])


def add_memo(title: str, content: str) -> Dict[str, Any]:
    """새 지식 메모/노트 추가 (옵시디언 지식 그래프 연동)"""
    data = load_memo_data()
    if "notes" not in data:
        data["notes"] = []
    
    clean_content = content.strip()
    if not title.strip():
        first_line = clean_content.splitlines()[0] if clean_content else "새 메모"
        title = first_line[:25]

    note_obj = {
        "id": f"note_{int(time.time()*1000)}",
        "title": title.strip(),
        "content": clean_content,
        "date": time.strftime("%Y-%m-%d %H:%M"),
    }
    data["notes"].insert(0, note_obj)
    save_memo_data(data)
    return note_obj


def update_memo(note_id: str, title: str, content: str) -> bool:
    """기존 메모 내용 수정"""
    data = load_memo_data()
    notes = data.get("notes", [])
    for n in notes:
        if n.get("id") == note_id:
            n["title"] = title.strip() or n.get("title", "무제 메모")
            n["content"] = content.strip()
            n["date"] = time.strftime("%Y-%m-%d %H:%M")
            return save_memo_data(data)
    return False


def delete_memo(note_id: str) -> bool:
    """메모 삭제"""
    data = load_memo_data()
    notes = data.get("notes", [])
    data["notes"] = [n for n in notes if n.get("id") != note_id]
    return save_memo_data(data)


def save_or_accumulate_memo(content: str, title: str = "", note_id: str = "") -> Dict[str, Any]:
    """메모 누적 저장 및 브리핑 포스트잇 동기화"""
    clean_content = content.strip()
    if not clean_content:
        return {}

    data = load_memo_data()
    if "notes" not in data:
        data["notes"] = []

    # 제목 자동 추출 (생략 시)
    if not title.strip():
        lines = [l.strip("•- \t") for l in clean_content.splitlines() if l.strip("•- \t")]
        title = lines[0][:25] if lines else "새 메모"

    # 기존 메모 수정인 경우
    if note_id:
        for n in data["notes"]:
            if n.get("id") == note_id:
                n["title"] = title.strip()
                n["content"] = clean_content
                n["date"] = time.strftime("%Y-%m-%d %H:%M")
                # 최신 메모를 quick_memo에도 반영
                data["quick_memo"] = clean_content
                save_memo_data(data)
                return n

    # 신규 누적 생성
    new_note = {
        "id": f"note_{int(time.time()*1000)}",
        "title": title.strip(),
        "content": clean_content,
        "date": time.strftime("%Y-%m-%d %H:%M"),
    }
    data["notes"].insert(0, new_note)
    data["quick_memo"] = clean_content
    save_memo_data(data)
    return new_note
