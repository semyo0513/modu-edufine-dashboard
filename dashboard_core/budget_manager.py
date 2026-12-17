# -*- coding: utf-8 -*-
"""학급/학년 배정 예산 실시간 모니터링 모듈 (budget_manager.py)
- 배정 예산(학급운영비, 교과재료비, 동아리비 등) 과목별 잔액 관리
- 실시간 집행률(%) 및 차트 데이터 산출
- 품의 연계 시 잔액 자동 차감 및 초과 지출 방지 경고
"""
import json
import os
import time
from pathlib import Path
from typing import List, Dict, Any, Optional

APP_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "edufine-dashboard"
BUDGET_FILE = APP_DIR / "budget_data.json"

DEFAULT_BUDGETS: List[Dict[str, Any]] = [
    {
        "id": "b1",
        "category": "학급운영비 (담임 학급 활동)",
        "allocated": 350000,
        "expenses": [
            {"id": "e1", "title": "학급 환경구성 문구류 구입", "amount": 42000, "date": "2026-03-12"},
            {"id": "e2", "title": "1학기 생일 축하 간식비", "amount": 65000, "date": "2026-04-20"},
            {"id": "e3", "title": "학급 단합대회 보드게임 구입", "amount": 38000, "date": "2026-05-18"}
        ]
    },
    {
        "id": "b2",
        "category": "교과실습재료비 (공통국어/활동)",
        "allocated": 500000,
        "expenses": [
            {"id": "e4", "title": "독서 토론 도서 20권 구입", "amount": 240000, "date": "2026-04-05"},
            {"id": "e5", "title": "신문 만들기 우드락 및 마커", "amount": 55000, "date": "2026-05-10"}
        ]
    },
    {
        "id": "b3",
        "category": "창체 동아리활동 지원비",
        "allocated": 300000,
        "expenses": [
            {"id": "e6", "title": "동아리 실습 공학 키트", "amount": 185000, "date": "2026-04-15"}
        ]
    },
    {
        "id": "b4",
        "category": "진로체험 및 상담활동비",
        "allocated": 200000,
        "expenses": [
            {"id": "e7", "title": "진로적성 검사지 구입", "amount": 90000, "date": "2026-05-02"}
        ]
    }
]


def load_budgets() -> List[Dict[str, Any]]:
    """배정 예산 목록 및 지출 내역 로드"""
    if BUDGET_FILE.exists():
        try:
            return json.loads(BUDGET_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    save_budgets(DEFAULT_BUDGETS)
    return DEFAULT_BUDGETS


def save_budgets(budgets: List[Dict[str, Any]]) -> bool:
    """예산 데이터 로컬 파일 저장"""
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        BUDGET_FILE.write_text(json.dumps(budgets, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except Exception:
        return False


def get_budget_summary() -> Dict[str, Any]:
    """전체 배정 예산, 총 지출액, 총 잔액 및 과목별 통계 산출"""
    budgets = load_budgets()
    total_allocated = sum(b.get("allocated", 0) for b in budgets)
    total_spent = 0
    items_summary = []

    for b in budgets:
        spent = sum(e.get("amount", 0) for e in b.get("expenses", []))
        total_spent += spent
        alloc = b.get("allocated", 0)
        bal = alloc - spent
        rate = round((spent / alloc * 100), 1) if alloc > 0 else 0.0

        items_summary.append({
            "id": b.get("id"),
            "category": b.get("category"),
            "allocated": alloc,
            "spent": spent,
            "balance": bal,
            "rate": rate,
            "expenses": b.get("expenses", [])
        })

    overall_rate = round((total_spent / total_allocated * 100), 1) if total_allocated > 0 else 0.0
    return {
        "total_allocated": total_allocated,
        "total_spent": total_spent,
        "total_balance": total_allocated - total_spent,
        "overall_rate": overall_rate,
        "items": items_summary
    }


def add_expense_record(budget_id: str, title: str, amount: int, date_str: str = "") -> bool:
    """새로운 지출 내역 기록 및 잔액 차감"""
    budgets = load_budgets()
    for b in budgets:
        if b.get("id") == budget_id:
            if "expenses" not in b:
                b["expenses"] = []
            b["expenses"].append({
                "id": f"e_{int(time.time()*1000)}",
                "title": title,
                "amount": amount,
                "date": date_str if date_str else time.strftime("%Y-%m-%d")
            })
            return save_budgets(budgets)
    return False


def add_budget_category(category: str, allocated: int) -> bool:
    """새로운 예산 과목 배정 추가"""
    budgets = load_budgets()
    new_id = f"b_{int(time.time()*1000)}"
    budgets.append({
        "id": new_id,
        "category": category,
        "allocated": allocated,
        "expenses": []
    })
    return save_budgets(budgets)


def delete_expense_record(budget_id: str, expense_id: str) -> bool:
    """지출 항목 삭제"""
    budgets = load_budgets()
    for b in budgets:
        if b.get("id") == budget_id:
            b["expenses"] = [e for e in b.get("expenses", []) if e.get("id") != expense_id]
            return save_budgets(budgets)
    return False
