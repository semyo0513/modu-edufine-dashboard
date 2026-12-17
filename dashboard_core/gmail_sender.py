# -*- coding: utf-8 -*-
"""지메일(Gmail) 발송 모듈 (gmail_sender.py)
- 대시보드 작성 노트/메모를 선생님의 지메일(Gmail)로 즉시 발송
- 웹 브라우저 Gmail 편지쓰기 화면 자동 채우기 및 전송 지원
"""
import urllib.parse
import webbrowser
from datetime import datetime
from typing import Tuple


def send_note_via_gmail(to_email: str, note_title: str, note_content: str) -> Tuple[bool, str]:
    """노트 내용을 Gmail로 발송 (원클릭 브라우저 연동 방식)"""
    if not note_content.strip():
        return False, "발송할 노트 내용이 비어 있습니다."

    subject = note_title.strip() if note_title.strip() else f"[교직메모] {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    
    # 본문 구성
    body_text = f"""{note_content.strip()}

--------------------------------------------------
발신: 모두의 에듀파인 & 나이스 스마트 데스크톱 AI 비서
작성일시: {datetime.now().strftime('%Y년 %m월 %d일 %H:%M:%S')}
"""

    params = {
        "view": "cm",
        "fs": "1",
        "su": subject,
        "body": body_text,
    }
    if to_email and "@" in to_email:
        params["to"] = to_email.strip()

    gmail_url = "https://mail.google.com/mail/?" + urllib.parse.urlencode(params)
    try:
        webbrowser.open(gmail_url)
        return True, "지메일 편지쓰기 창이 열렸습니다. 내용이 자동으로 채워졌습니다!"
    except Exception as e:
        return False, f"브라우저 실행 실패: {str(e)}"
