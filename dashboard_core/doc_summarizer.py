# -*- coding: utf-8 -*-
"""수신공문 AI 3줄 요약 및 마감기한 D-day 봇 모듈 (doc_summarizer.py)
- 에듀파인 수신 공문 및 공람 문서를 Gemini AI로 3줄 요약
- 제출 마감일시 자동 추출 및 D-day 계산
- 대시보드 캘린더 자동 등록 연동
"""
import json
import re
import urllib.parse
import urllib.request
from datetime import datetime, date
from typing import Dict, Any, Tuple, Optional
from . import calendar_manager


SUMMARIZE_SYSTEM_PROMPT = """당신은 시도교육청 및 일선 학교의 최고 공문서 행정 분석 전문가입니다.
사용자가 입력한 교육청/학교 수신 공문 또는 기안문 텍스트를 분석하여 아래 JSON 규격으로만 정확하게 응답하세요. 다른 설명이나 마크다운 코드블럭(```json) 없이 순수 JSON만 출력하세요.

{
  "title": "공문 핵심 제목 요약",
  "summary_3lines": [
    "1. (추진 목적 및 대상 요약)",
    "2. (주요 핵심 사업/운영 내용)",
    "3. (행정 협조사항 및 주의점)"
  ],
  "due_date": "YYYY-MM-DD (제출 마감일, 문서에 없으면 오늘+7일 후 날짜)",
  "due_time": "HH:MM (마감 시간, 없으면 17:00)",
  "d_day": 0,
  "action_items": [
    "담당 부서 제출 기한 준수",
    "붙임 양식 작성 제출"
  ],
  "has_attachment": true
}
"""

SAMPLE_DOCUMENTS = {
    "방과후": {
        "title": "[안내] 2026학년도 1학기 방과후학교 운영 결과 및 수강료 정산 보고 제출 안내",
        "content": """수신: 관내 각급 학교장
제목: 2026학년도 1학기 방과후학교 프로그램 운영 결과 및 수강료 정산 보고 제출 안내

1. 관련: 2026 방과후학교 운영 기본계획 (미래교육과-4821호)
2. 2026학년도 1학기 방과후학교 프로그램이 원활히 마무리됨에 따라, 운영 결과 및 교육청 지원 예산 정산 보고를 다음과 같이 요청하오니 기한 내 제출하여 주시기 바랍니다.
  가. 제출 대상: 관내 전 초·중·고등학교
  나. 제출 기한: 2026. 11. 14. (금) 17:00까지 (기한 엄수)
  다. 제출 방법: K-에듀파인 수신처 '미래교육과'로 업무관리시스템 공문 제출
  라. 제출 서식: [붙임 1] 운영 실적 보고서 1부, [붙임 2] 정산 내역서(엑셀) 1부
  마. 행정 사항: 집행 잔액 발생 시 반납 처리 절차 준수

붙임 1. 2026학년도 1학기 방과후학교 운영 실적 보고 서식 1부.
붙임 2. 강사비 및 운영비 집행 정산 내역서 1부. 끝."""
    },
    "안전점검": {
        "title": "[보고] 2026학년도 동절기 학교 안전점검 및 소방시설 종합 진단 계획 제출 건",
        "content": """수신: 본교 전 교직원 및 행정실
제목: 2026학년도 동절기 학교 시설물 안전점검 및 소방 종합 진단 추진 계획

1. 관련: 시설안전관리과-1102호 (동절기 재해예방 안전점검 지침)
2. 겨울철 한파 및 화재 예방을 위하여 본교 전 구역에 대한 안전점검을 다음과 같이 실시합니다.
  가. 점검 기간: 2026. 11. 10. (월) ~ 2026. 11. 12. (수)
  나. 점검 대상: 각 교실 전열기구, 과학실 실험기자재, 소화기 및 비상구 피난로
  다. 부서별 조치사항:
    1) 각 학급 담임교사: 교실 전열기구 플러그 분리 및 화재 위험 요소 사전 점검
    2) 행정실: 소방시설 종합 정밀점검 결과 취합 및 교육청 보고
  라. 최종 보고서 제출: 2026. 11. 13. (목) 16:00까지 교무실 안전부장 제출

붙임 동절기 시설물 자체점검 체크리스트 1부. 끝."""
    },
    "교육과정": {
        "title": "[공람] 2027학년도 학교 교육과정 편제표(안) 교원 의견 수렴 안내",
        "content": """수신: 본교 전 교원
제목: 2027학년도 입학생 3개년 교육과정 편제표(안) 교원 의견 수렴

1. 2022 개정 교육과정 도입에 따른 2027학년도 입학생 교육과정 편제표 초안에 대하여 교원 의견을 수렴합니다.
2. 검토 기간: 2026. 11. 07. (금) ~ 2026. 11. 11. (화) 16:30까지
3. 의견 제출처: 교육과정부 연구실 (담당교사 메신저 회신 가능)
4. 향후 일정: 교원 의견 반영 후 학교교육과정위원회 심의 (11. 14. 예정)"""
    }
}


def summarize_official_document(
    api_key: str,
    doc_text: str,
    model_name: str = "gemini-2.5-flash-lite",
) -> Tuple[bool, Dict[str, Any], str]:
    """Gemini API를 호출하여 공문 3줄 요약 및 D-day 계산"""
    if not api_key or not api_key.strip():
        return False, {}, "Gemini API Key가 설정되지 않았습니다."
    if not doc_text or not doc_text.strip():
        return False, {}, "분석할 공문 본문이 비어 있습니다."

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key.strip()}"

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": f"다음 수신 공문을 분석하여 JSON으로만 응답하세요:\n\n{doc_text}"}]
            }
        ],
        "systemInstruction": {
            "parts": [{"text": SUMMARIZE_SYSTEM_PROMPT}]
        },
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 1024,
            "responseMimeType": "application/json",
        }
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            candidates = data.get("candidates", [])
            if not candidates:
                return False, {}, "Gemini 응답에 내용이 없습니다."

            content_part = candidates[0].get("content", {}).get("parts", [{}])[0]
            raw_text = content_part.get("text", "").strip()

            # 마크다운 코드블록 제거
            if raw_text.startswith("```"):
                lines = raw_text.splitlines()
                raw_text = "\n".join(lines[1:-1]).strip()

            result = json.loads(raw_text)

            # D-day 정밀 계산
            due_str = result.get("due_date", "")
            try:
                due_dt = datetime.strptime(due_str, "%Y-%m-%d").date()
                today = date.today()
                delta = (due_dt - today).days
                result["d_day"] = delta
            except Exception:
                result["d_day"] = 0

            return True, result, "공문 분석이 성공적으로 완료되었습니다."
    except Exception as e:
        return False, {}, f"공문 분석 중 오류: {str(e)}"


def register_due_to_calendar(doc_result: Dict[str, Any]) -> Tuple[bool, str]:
    """분석된 공문 마감일을 캘린더에 자동 등록"""
    due_date = doc_result.get("due_date", date.today().strftime("%Y-%m-%d"))
    due_time = doc_result.get("due_time", "17:00")
    title = f"🔔 [공문마감] {doc_result.get('title', '공문 제출 마감')}"
    memo = "\n".join(doc_result.get("summary_3lines", []))

    try:
        ev = calendar_manager.add_event(due_date, due_time, title, "교무", memo)
        return True, f"'{due_date} {due_time}' 마감 일정이 캘린더에 등록되었습니다."
    except Exception as e:
        return False, f"캘린더 등록 오류: {str(e)}"
