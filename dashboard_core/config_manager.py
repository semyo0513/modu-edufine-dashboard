# -*- coding: utf-8 -*-
"""설정 관리 모듈 (config_manager.py)
- 사용자 설정 로드 및 저장
- 기존 neis-automation의 teacher_config.json과의 호환 및 연동
- Gemini API Key, NEIS Open API 설정, 화면 위치 및 투명도 등 관리
"""
import json
import os
from pathlib import Path
from typing import Dict, Any

APP_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "edufine-dashboard"
CONFIG_FILE = APP_DIR / "config.json"
LEGACY_CONFIG_FILE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "neis-automation" / "teacher_config.json"

DEFAULT_CONFIG: Dict[str, Any] = {
    # 학교 및 나이스 정보
    "school_name": "",              # 설정 화면에서 입력
    "school_code": "",              # NEIS 표준 학교코드 (설정 화면에서 학교 검색)
    "office_code": "S10",          # 경남교육청 기본값
    "office_name": "경상남도교육청",
    "school_type": "중학교",         # 초등학교, 중학교, 고등학교, 특수학교
    "grade": "1",
    "class_num": "7",
    "subject": "국어",
    
    # NEIS Open API
    "neis_api_key": "",           # NEIS 교육정보 개방포털 인증키 (없으면 기본 샘플키 모드로 동작)
    
    # Gemini API 설정
    "gemini_api_key": "",
    "gemini_model": "gemini-2.5-flash-lite", # 기본 Flash Lite 모델 (빠르고 경제적)
    
    # 시스템 접속 URL
    "portal_url": "https://gne.eduptl.kr",
    "neis_url": "https://gne.neis.go.kr",
    "edufine_url": "https://klef.gne.go.kr",
    
    # 인증서 정보
    "cert_name": "",              # 공동인증서 이름
    "contact": "010-1234-5678",   # 복무 신청 비상 연락처
    "approval_line": "기본결재선", # 나이스 복무 개인결재선 프리셋 이름
    
    # 구글 연동 설정
    "google_sync_enabled": False,
    "google_calendar_id": "primary",
    "gmail_recipient": "",        # 노트 자동 발송 대상 이메일 주소
    "auto_send_note": False,      # 노트 작성 시 지메일 자동 발송 여부
    
    # 대시보드 UI 설정
    "always_on_top": True,
    "opacity": 0.95,
    "widget_mode": "mini",        # "mini" (컴팩트 런처) 또는 "dashboard" (전체 대시보드)
    "geometry_mini": "820x68+100+50",
    "geometry_full": "1080x740+80+50",
    "theme": "light",
}


def get_app_dir() -> Path:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    return APP_DIR


def load_config() -> Dict[str, Any]:
    cfg = DEFAULT_CONFIG.copy()
    
    # 1. 기존 teacher_config.json에서 유용한 정보 가져오기
    if LEGACY_CONFIG_FILE.exists():
        try:
            legacy = json.loads(LEGACY_CONFIG_FILE.read_text(encoding="utf-8"))
            if legacy.get("school_name"):
                cfg["school_name"] = legacy["school_name"]
            if legacy.get("school_code"):
                cfg["school_code"] = str(legacy["school_code"])
            if legacy.get("school_office"):
                cfg["office_code"] = legacy["school_office"]
            if legacy.get("grade"):
                cfg["grade"] = str(legacy["grade"])
            if legacy.get("class"):
                cfg["class_num"] = str(legacy["class"])
            if legacy.get("cert_name"):
                cfg["cert_name"] = legacy["cert_name"]
            if legacy.get("neis_url"):
                cfg["neis_url"] = legacy["neis_url"]
            if legacy.get("approval_line"):
                cfg["approval_line"] = legacy["approval_line"]
        except Exception:
            pass

    # 2. 현재 앱 config.json 로드
    if CONFIG_FILE.exists():
        try:
            user_cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            cfg.update(user_cfg)
        except Exception:
            pass

    return cfg


def save_config(updates: Dict[str, Any]) -> Dict[str, Any]:
    current = load_config()
    current.update(updates)
    get_app_dir()
    CONFIG_FILE.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")

    # teacher_config.json 에도 contact 및 관련 설정 동기화
    if LEGACY_CONFIG_FILE.exists():
        try:
            legacy = json.loads(LEGACY_CONFIG_FILE.read_text(encoding="utf-8"))
            if "contact" in updates:
                legacy["contact"] = updates["contact"]
            if "approval_line" in updates:
                legacy["approval_line"] = updates["approval_line"]
            LEGACY_CONFIG_FILE.write_text(json.dumps(legacy, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    return current
