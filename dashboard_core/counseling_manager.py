# -*- coding: utf-8 -*-
"""학생 상담 일지 & 위기 징후 케어 타임라인 모듈 (counseling_manager.py)
- 학생별 상담 기록 누적 및 상담 타임라인 관리
- 정서/심리, 교우관계/폭력, 출결/건강 위기 키워드 AI 패턴 분석
- 위기 징후 감지 시 관심/집중케어 알림 배지 부여
"""
import json
import os
import time
from pathlib import Path
from typing import List, Dict, Any, Tuple

APP_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "edufine-dashboard"
COUNSELING_FILE = APP_DIR / "counseling_data.json"

# 위기 징후 키워드 사전
RISK_KEYWORDS = {
    "심리정서": ["우울", "불안", "눈물", "자해", "무기력", "죽고", "포기", "외로움", "불면"],
    "교우폭력": ["따돌림", "은따", "욕설", "싸움", "폭행", "괴롭힘", "갈등", "소외", "협박"],
    "출결건강": ["두통", "복통", "보건실", "지각", "무단", "결석", "조퇴", "구토", "어지러움"]
}


def load_counseling_data() -> Dict[str, List[Dict[str, Any]]]:
    """학생별 상담 기록 로드 (키: student_id)"""
    if COUNSELING_FILE.exists():
        try:
            return json.loads(COUNSELING_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_counseling_data(data: Dict[str, List[Dict[str, Any]]]) -> bool:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        COUNSELING_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except Exception:
        return False


def get_student_timeline(student_id: str) -> List[Dict[str, Any]]:
    """특정 학생의 전체 상담 기록 타임라인 (최신순 정렬)"""
    data = load_counseling_data()
    records = data.get(student_id, [])
    return sorted(records, key=lambda x: x.get("date", ""), reverse=True)


def add_counseling_record(
    student_id: str,
    target_date: str,
    category: str,
    topic: str,
    content: str,
    action_plan: str = ""
) -> bool:
    """새로운 학생 상담 일지 등록"""
    data = load_counseling_data()
    if student_id not in data:
        data[student_id] = []

    record = {
        "id": f"c_{int(time.time()*1000)}",
        "date": target_date if target_date else time.strftime("%Y-%m-%d"),
        "category": category,      # 교우관계, 학업진로, 정서심리, 출결건강, 가정환경
        "topic": topic,
        "content": content,
        "action_plan": action_plan,
        "created_at": time.strftime("%Y-%m-%d %H:%M")
    }
    data[student_id].append(record)
    return save_counseling_data(data)


def analyze_risk_signs(student_obj: Dict[str, Any], counseling_records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """학생의 관찰 메모와 상담 기록 전체를 분석하여 위기 징후 등급 및 사유 산출"""
    all_texts = []
    if student_obj.get("memos"):
        all_texts.append(student_obj["memos"])
    for r in counseling_records:
        all_texts.append(f"{r.get('topic', '')} {r.get('content', '')}")

    combined_text = " ".join(all_texts)

    detected_risks = {}
    total_risk_score = 0

    for domain, kws in RISK_KEYWORDS.items():
        found = [k for k in kws if k in combined_text]
        if found:
            detected_risks[domain] = found
            total_risk_score += len(found)

    # 등급 판정
    if total_risk_score >= 4 or "자해" in combined_text or "폭행" in combined_text or "따돌림" in combined_text:
        level = "RED"
        badge_text = "🔴 집중 케어 필요"
    elif total_risk_score >= 1:
        level = "YELLOW"
        badge_text = "🟡 관심 관찰 대상"
    else:
        level = "GREEN"
        badge_text = "🟢 안정적"

    reasons = []
    for domain, f_words in detected_risks.items():
        reasons.append(f"• [{domain}] 감지 키워드: {', '.join(f_words)}")

    return {
        "level": level,
        "badge_text": badge_text,
        "score": total_risk_score,
        "reasons": reasons if reasons else ["특이 위기 징후가 발견되지 않은 안정적인 상태입니다."]
    }
