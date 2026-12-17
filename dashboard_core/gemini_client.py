# -*- coding: utf-8 -*-
"""Gemini AI 연동 모듈 (gemini_client.py)
- Gemini 3.1 Flash-Lite / 2.5 Flash-Lite API를 활용한 학교생활기록부 자동 생성기
- 교육부 훈령 및 기재요령(행발, 과특, 자율, 동아리, 진로) 준수 프롬프트
- NEIS 바이트 계산(한글 3바이트, 줄바꿈 2바이트, 영문/숫자 1바이트) 및 금지어 필터링
"""
import json
import re
import urllib.parse
import urllib.request
from typing import Dict, Any, Tuple, List

# 교육부 생활기록부 기재 금지어 목록
FORBIDDEN_KEYWORDS = [
    "토익", "TOEIC", "토플", "TOEFL", "텝스", "TEPS", "테셋", "TESAT", "한경",
    "올림피아드", "교외수상", "교외상", "외부상", "경시대회", "인증시험", "한국사능력검정",
    "부모", "아버지", "어머니", "교수", "대표이사", "의사", "변호사", "판사", "검사",
    "논문", "학회지", "소논문", "특허", "출원", "해외연수", "어학연수", "K-MOOC"
]

CATEGORY_PROMPTS = {
    "행동특성 및 종합의견": (
        "학생의 1년간 학교생활 전반을 관찰한 결과를 바탕으로 '행동특성 및 종합의견'을 작성합니다.\n"
        "핵심인성역량(배려, 나눔, 협력, 타인존중, 규칙준수, 자기조절, 갈등관리, 성실성 등) 중 두드러진 역량을 중심으로 "
        "구체적인 일화나 행동 변화 과정을 담아 학생의 성장 잠재력이 돋보이도록 작성하세요."
    ),
    "교과 세부능력 및 특기사항": (
        "해당 교과(과목)의 성취기준과 수업 과정에서의 학생의 학습 태도, 개념 이해도, 탐구 역량, 과제 수행 능력을 바탕으로 '과세특'을 작성합니다.\n"
        "단순히 수업을 열심히 들었다는 평가보다는, 어떤 주제에 관심을 가지고 어떻게 탐구하여 무엇을 깨닫고 발전했는지를 "
        "구체적인 활동과 산출물(보고서, 발표, 토론, 질문 등)을 연결하여 전문적으로 서술하세요."
    ),
    "자율활동": (
        "학급 자치활동, 학교 행사, 인성/안전/환경 프로젝트 등에서 학생이 보여준 자율성과 책임감, 협업 태도를 중심으로 작성합니다.\n"
        "자신이 맡은 역할에 솔선수범하고 구성원들의 화합을 이끌어낸 과정을 부각하세요."
    ),
    "동아리활동": (
        "동아리 내에서의 전공/적성 관련 심화 탐구, 협동 프로젝트, 실험/실습 등에서의 적극적인 참여와 성취를 중심으로 작성합니다."
    ),
    "진로활동": (
        "자신의 진로 희망 및 관심 분야와 연계하여 진행한 독서, 전공 탐색, 직업인 인터뷰, 진로 체험 활동을 통해 사고가 확장된 과정을 작성합니다."
    ),
}


def calculate_neis_bytes(text: str) -> Dict[str, int]:
    """나이스 규격 바이트 및 글자수 계산
    - 나이스 기준: 한글 3바이트, 줄바꿈 2바이트(\r\n), 영문/숫자/공백/기호 1바이트
    """
    if not text:
        return {"chars": 0, "bytes": 0, "korean": 0, "other": 0}
    
    chars = len(text)
    total_bytes = 0
    korean_count = 0
    
    for ch in text:
        if ch == '\n':
            total_bytes += 2
        elif ord(ch) >= 0xac00 and ord(ch) <= 0xd7a3: # 한글 음절
            total_bytes += 3
            korean_count += 1
        elif ord(ch) >= 0x1100 and ord(ch) <= 0x11ff: # 한글 자모
            total_bytes += 3
            korean_count += 1
        else:
            total_bytes += 1
            
    return {
        "chars": chars,
        "bytes": total_bytes,
        "korean": korean_count,
        "other": chars - korean_count
    }


def check_forbidden_words(text: str) -> List[str]:
    """기재 금지어 검출"""
    found = []
    for word in FORBIDDEN_KEYWORDS:
        if word in text:
            found.append(word)
    return found


def generate_student_record(
    api_key: str,
    category: str,
    student_info: Dict[str, str],
    memo_records: str,
    subject: str = "",
    target_bytes: int = 1500,
    model_name: str = "gemini-2.5-flash-lite",
) -> Tuple[bool, str, Dict[str, Any]]:
    """Gemini API를 호출하여 생활기록부 문구 생성
    Returns: (성공 여부, 생성된 문구 또는 에러 메시지, 메타데이터)
    """
    if not api_key or not api_key.strip():
        return False, "Gemini API Key가 설정되지 않았습니다. [설정] 탭에서 API Key를 입력해 주세요.", {}

    category_guide = CATEGORY_PROMPTS.get(category, CATEGORY_PROMPTS["행동특성 및 종합의견"])
    target_chars = int(target_bytes / 3) # 대략적인 한글 기준 목표 글자수

    system_instruction = (
        "당신은 대한민국 교육부의 최신 학교생활기록부 기재요령을 완벽하게 숙지하고 있는 20년 경력의 베테랑 교사입니다.\n"
        "주어진 학생 관찰 기록과 메모를 바탕으로 공식 학교생활기록부에 즉시 등록할 수 있는 최고 품질의 문장을 작성하세요.\n\n"
        "【필수 기재 원칙】\n"
        "1. 문체: 학생의 성장과 변화에 초점을 맞추어 '~함.', '~임.', '~모습을 보임.', '~역량을 발휘함.' 등 공식 서술형 종결어미를 사용하세요.\n"
        "2. 금지 사항(엄격 준수): 공인어학성적, 교외 수상실적, 교외 인증시험, 교외 경시대회, 부모 및 친인척의 사회·경제적 지위(직업), "
        "논문/학회지/출원, 해외 어학연수 등 어떠한 사교육 유발 요소도 절대 포함해서는 안 됩니다.\n"
        f"3. 분량 조절: 나이스 기준 약 {target_bytes} 바이트(공백 포함 약 {target_chars}자 내외)에 맞추어 밀도 높고 완성도 있게 작성하세요.\n"
        "4. 학생 이름은 본문에 직접 명시하지 않고('김민준 학생은' 등 금지) 주어를 생략하거나 '수업 중', '활동에서' 등으로 자연스럽게 연결하세요.\n"
        "5. 오직 최종 생기부 기재 문안 본문만 출력하고, 불필요한 서두나 해설, 큰따옴표는 넣지 마세요."
    )

    user_prompt = f"""[항목] {category}
[학생 정보] {student_info.get('grade', '1')}학년 {student_info.get('class_num', '1')}반 {student_info.get('name', '학생')} (역할/특징: {student_info.get('role', '일반')})
"""
    if subject and category == "교과 세부능력 및 특기사항":
        user_prompt += f"[교과목] {subject}\n"

    user_prompt += f"""[항목별 작성 지침]
{category_guide}

[선생님의 누적 관찰 메모 및 특기사항]
{memo_records if memo_records.strip() else "평소 수업에 성실히 참여하며 친구들과 원만한 관계를 유지함."}

위 관찰 메모를 바탕으로 공식 생활기록부 문구를 작성해 주세요."""

    # API 엔드포인트: v1beta
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key.strip()}"

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": user_prompt}]
            }
        ],
        "systemInstruction": {
            "parts": [{"text": system_instruction}]
        },
        "generationConfig": {
            "temperature": 0.7,
            "maxOutputTokens": 2048,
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
            generated_text = content_part.get("text", "").strip()

            # 불필요한 마크다운 백틱 제거
            if generated_text.startswith("```") and generated_text.endswith("```"):
                lines = generated_text.splitlines()
                generated_text = "\n".join(lines[1:-1]).strip()

            byte_info = calculate_neis_bytes(generated_text)
            forbidden_found = check_forbidden_words(generated_text)

            meta = {
                "bytes": byte_info["bytes"],
                "chars": byte_info["chars"],
                "forbidden_words": forbidden_found,
                "model": model_name
            }
            return True, generated_text, meta

    except urllib.error.HTTPError as e:
        err_msg = e.read().decode("utf-8", errors="ignore")
        try:
            err_json = json.loads(err_msg)
            msg = err_json.get("error", {}).get("message", err_msg)
        except Exception:
            msg = str(e)
        return False, f"Gemini API 오류 ({e.code}): {msg}", {}
    except Exception as e:
        return False, f"연결 오류: {str(e)}", {}
