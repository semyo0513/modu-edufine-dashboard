# -*- coding: utf-8 -*-
"""구글 연동 모듈 (google_integration.py)
- 구글 캘린더 일정 조회
- 지메일(Gmail) 및 구글 캘린더 웹 바로가기
- 기존 neis-automation OAuth 토큰 연동 지원
"""
import os
import webbrowser
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List, Dict, Any

LEGACY_BASE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "neis-automation"
TOKEN_FILE = LEGACY_BASE / "token.json"


def open_google_calendar():
    """구글 캘린더 웹 브라우저 열기"""
    webbrowser.open("https://calendar.google.com")


def open_gmail():
    """지메일 웹 브라우저 열기"""
    webbrowser.open("https://mail.google.com")


def get_upcoming_events(max_results: int = 5) -> List[Dict[str, str]]:
    """구글 캘린더에서 오늘 및 다가오는 일정 조회"""
    if not TOKEN_FILE.exists():
        return []

    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE))
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                from google.auth.transport.requests import Request
                creds.refresh(Request())
            else:
                return []

        service = build("calendar", "v3", credentials=creds)
        now = datetime.now(timezone.utc).isoformat()
        
        events_result = service.events().list(
            calendarId="primary",
            timeMin=now,
            maxResults=max_results,
            singleEvents=True,
            orderBy="startTime"
        ).execute()

        items = events_result.get("items", [])
        events = []
        for item in items:
            start = item["start"].get("dateTime", item["start"].get("date"))
            # 보기 편한 포맷으로 변환
            try:
                if "T" in start:
                    dt = datetime.fromisoformat(start)
                    time_str = dt.strftime("%m/%d %H:%M")
                else:
                    time_str = start[5:] + " (종일)"
            except Exception:
                time_str = start

            events.append({
                "summary": item.get("summary", "(제목 없음)"),
                "time": time_str,
                "id": item.get("id", ""),
            })
        return events
    except Exception:
        return []
