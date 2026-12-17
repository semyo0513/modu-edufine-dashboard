# -*- coding: utf-8 -*-
"""공문서 기안 및 행정 자동화 AI 비서 모듈 (document_assistant.py)
- 핵심 내용 키워드 입력 시 대한민국 교육부/행안부 공문서 규격에 맞춘 기안문 자동 생성 (Gemini AI)
- K-에듀파인 기안기 연동 및 공문서 서식 표준화
"""
import json
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Dict, Any, Tuple


DOCUMENT_SYSTEM_PROMPT = """당신은 대한민국 시도교육청 및 각급 학교에서 20년간 공문서 기안 및 감사를 담당한 최고 수석 행정 전문가입니다.
사용자가 입력한 핵심 내용과 요청 사항을 바탕으로, 행정안전부 '행정 효율과 협업 촉진에 관한 규정' 및 교육부 공문서 작성 원칙에 부합하는 완벽한 공문 기안문(내부결재 또는 시행문)을 작성하세요.

【필수 공문서 작성 규칙】
1. 항목 구분 번호 체계 엄격 준수:
   1. (첫째 항목)
     가. (둘째 항목)
       1) (셋째 항목)
         가) (넷째 항목)
2. 문체: 명확하고 정중한 공문서 표준 어미(~하고자 합니다, ~를 안내하오니 적극 협조하여 주시기 바랍니다 등) 사용
3. 필수 구성 요소:
   - 관련 근거 (관련 법령, 교육청 지침, 학교 교육계획 등)
   - 추진 목적 및 배경
   - 주요 추진 내용 (일시, 장소, 대상, 세부 계획 등)
   - 행정 사항 및 예산 소요액
   - 붙임 (첨부 계획서 또는 세부 명단)
   - 끝 표시 (본문 마지막 글자에서 두 칸 띄우고 "끝." 표시)
4. 오직 공문서 본문(제목, 관련, 내용, 행정사항, 붙임)만 깔끔하게 출력하고 서두나 잡담은 포함하지 마세요.
"""


def generate_official_document(
    api_key: str,
    title_hint: str,
    content_points: str,
    doc_type: str = "내부결재(계획)",
    related_basis: str = "",
    model_name: str = "gemini-2.5-flash-lite",
) -> Tuple[bool, str, Dict[str, Any]]:
    """Gemini API를 호출하여 공식 공문 기안문 작성"""
    if not api_key or not api_key.strip():
        return False, "Gemini API Key가 설정되지 않았습니다. [환경설정] 탭에서 입력해 주세요.", {}

    user_prompt = f"""[공문 종류] {doc_type}
[제목/주제] {title_hint.strip() if title_hint.strip() else '2026학년도 교직 업무 추진 계획'}
[관련 근거] {related_basis.strip() if related_basis.strip() else '2026학년도 본교 교육과정 운영 계획'}

[기안 핵심 내용 및 메모]
{content_points.strip() if content_points.strip() else '주요 추진 일정, 운영 방안, 예산 집행 사항 포함'}

위 내용을 토대로 학교에서 에듀파인에 즉시 결재 올릴 수 있는 고품질 공문 기안문을 완성해 주세요."""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key.strip()}"

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": user_prompt}]
            }
        ],
        "systemInstruction": {
            "parts": [{"text": DOCUMENT_SYSTEM_PROMPT}]
        },
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": 3072,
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
                return False, "Gemini 응답에 내용이 없습니다.", {}
            
            content_part = candidates[0].get("content", {}).get("parts", [{}])[0]
            text = content_part.get("text", "").strip()

            if text.startswith("```") and text.endswith("```"):
                lines = text.splitlines()
                text = "\n".join(lines[1:-1]).strip()

            return True, text, {"model": model_name, "chars": len(text)}
    except Exception as e:
        return False, f"공문서 생성 중 오류: {str(e)}", {}
