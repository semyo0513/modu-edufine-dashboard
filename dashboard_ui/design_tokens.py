# -*- coding: utf-8 -*-
"""모두의 대시보드 디자인 토큰 (design_tokens.py)
- 테마: JARVIS Cyber-Glassmorphism (아이언맨 자비스 + 애플 비전OS 퓨전 3D 테마)
- 깊이감 있는 다크 스페이스 베이스 (#070B14, #0A0F1D)
- 아크 리액터 네온 시안 (#00F0FF, #38BDF8) & 홀로그래픽 퍼플 (#A855F7, #C084FC)
- 3D 입체 크리스탈 글래스 카드 & 네온 엣지
"""

# ==========================================
# 1. 사이버틱 & 애플 글래스 색상 시스템
# ==========================================
class Colors:
    # 딥 스페이스 & 사이버 베이스 (Dark Space Void)
    BG_VOID = "#050811"             # 우주 심연 딥 블랙
    BG = "#080E1A"                  # 메인 캔버스 딥 다크 스페이스
    BG_SPACE = "#080E1A"            # 사이버 스페이스 배경
    PANEL_SURFACE = "#0B1528"       # 내부 패널 서피스

    # 3D 입체 글래스 카드 (Glassmorphic Cards)
    CARD_BG = "#0D182E"             # 반투명 느낌의 다크 사파이어 글래스
    CARD_HOVER = "#132342"          # 카드 호버 시 네온 반응
    CARD_ACTIVE = "#1A2E56"
    BORDER = "#1E355B"              # 3D 글래스 외곽 엣지
    BORDER_STRONG = "#00F0FF"       # 네온 시안 강조 엣지 (포커스/활성)
    BORDER_CYAN = "#00F0FF"         # 자비스 시그니처 네온 테두리
    BORDER_PURPLE = "#A855F7"       # 홀로그램 퍼플 테두리

    # 사이드바 & 헤더 (Command Center HUD)
    NAVY = "#060B16"                # 딥 사이버 블랙 (사이드바)
    NAVY_HOVER = "#0F1F38"          # 메뉴 호버
    NAVY_ACTIVE = "#00F0FF"         # 메뉴 활성 (시안 네온)
    NAVY_ACTIVE_BG = "#0C2340"      # 메뉴 활성 배경
    NAVY_BORDER = "#152238"         # 헤더/사이드바 경계

    # 자비스 아크 리액터 & 네온 발광 (Arc Reactor & Hologram)
    PRIMARY = "#00F0FF"             # 자비스 네온 시안 (Core)
    PRIMARY_HOVER = "#38BDF8"       # 라이트 시안
    PRIMARY_ACTIVE = "#0284C7"      # 딥 시안
    PRIMARY_LIGHT = "#082F49"       # 네온 시안 은은한 백라이트
    ACCENT_CYAN = "#00F0FF"
    ACCENT_GLOW = "#38BDF8"
    ACCENT_PURPLE = "#A855F7"       # 홀로그래픽 퍼플
    ACCENT_MAGENTA = "#EC4899"      # 사이버 마젠타
    ACCENT_AMBER = "#F59E0B"        # 홀로 골드
    ACCENT_EMERALD = "#10B981"      # 퀀텀 에메랄드

    # 텍스트 색상 (High Contrast Cyber Typography)
    TEXT = "#F1F5F9"                # 브라이트 화이트 (메인 본문)
    TEXT_PRIMARY = "#FFFFFF"        # 순백 강조
    TEXT_MUTED = "#94A3B8"          # 실버 그레이 (보조 텍스트)
    TEXT_PLACEHOLDER = "#475569"    # 다크 실버
    TEXT_WHITE = "#FFFFFF"
    TEXT_CYAN = "#00F0FF"           # 자비스 네온 텍스트
    TEXT_GOLD = "#FBBF24"           # 럭셔리 골드 텍스트

    # 시맨틱 상태 색상 (HUD Indicators)
    SUCCESS = "#10B981"             # 네온 에메랄드 (온라인, 성공)
    SUCCESS_LIGHT = "#064E3B"
    WARNING = "#F59E0B"             # 네온 앰버 (경고, 확인 요망)
    WARNING_LIGHT = "#78350F"
    DANGER = "#F43F5E"              # 네온 로즈 (위험, 마감 임박)
    DANGER_LIGHT = "#881337"

    # HUD 칩 & 용지
    CHIP_BG = "#0B172B"             # 다크 칩 배경
    CHIP_BORDER = "#1E355B"         # 칩 엣지
    A4_BG = "#0F1A30"               # 사이버 기안문 배경
    A4_SHADOW = "#00F0FF"           # 네온 글로우 그림자

    # 3D 타임라인 & 매트릭스 파스텔 네온
    MATRIX_PINK_BG = "#2A1224"
    MATRIX_PINK_FG = "#F472B6"
    MATRIX_PINK_BORDER = "#831843"

    MATRIX_PURPLE_BG = "#1F1538"
    MATRIX_PURPLE_FG = "#C084FC"
    MATRIX_PURPLE_BORDER = "#581C87"

    MATRIX_CYAN_BG = "#08253B"
    MATRIX_CYAN_FG = "#38BDF8"
    MATRIX_CYAN_BORDER = "#0369A1"

    MATRIX_EMERALD_BG = "#092E25"
    MATRIX_EMERALD_FG = "#34D399"
    MATRIX_EMERALD_BORDER = "#065F46"

    MATRIX_EMPTY_BG = "#091122"
    MATRIX_EMPTY_FG = "#334155"

    # 홀로그램 포스트잇 큐브 (Glass Notes)
    HOLO_NOTE_YELLOW_BG = "#26200A"
    HOLO_NOTE_YELLOW_BORDER = "#D97706"
    HOLO_NOTE_YELLOW_FG = "#FDE68A"

    HOLO_NOTE_GREEN_BG = "#0A261A"
    HOLO_NOTE_GREEN_BORDER = "#059669"
    HOLO_NOTE_GREEN_FG = "#A7F3D0"

    HOLO_NOTE_PINK_BG = "#2B0F1E"
    HOLO_NOTE_PINK_BORDER = "#BE185D"
    HOLO_NOTE_PINK_FG = "#FBCFE8"

    HOLO_NOTE_BLUE_BG = "#0A2033"
    HOLO_NOTE_BLUE_BORDER = "#0284C7"
    HOLO_NOTE_BLUE_FG = "#BAE6FD"


# ==========================================
# 2. 타이포그래피 (Typography)
# ==========================================
class Fonts:
    FAMILY = "Malgun Gothic"
    FAMILY_CODE = "Consolas"

    # 3D HUD & 시계
    CLOCK_TIME = (FAMILY, 28, "bold")       # 자비스 HUD 대형 디지털 시계
    CLOCK_DATE = (FAMILY, 14, "bold")       # 상단 날짜
    WEATHER_INFO = (FAMILY, 10, "bold")     # 센서/기상 인디케이터

    TITLE_PAGE = (FAMILY, 16, "bold")       # 페이지 헤더
    TITLE_CARD = (FAMILY, 12, "bold")       # 카드 타이틀
    SUBTITLE = (FAMILY, 11, "bold")         # 소제목, HUD 라벨
    BODY = (FAMILY, 10, "normal")           # 본문
    BODY_BOLD = (FAMILY, 10, "bold")        # 본문 강조
    CAPTION = (FAMILY, 9, "normal")         # 캡션, 보조 텍스트
    CAPTION_BOLD = (FAMILY, 9, "bold")      # 캡션 강조
    TINY = (FAMILY, 8, "normal")            # 초소형 레이블
    TINY_BOLD = (FAMILY, 8, "bold")         # 초소형 강조 레이블
    BUTTON = (FAMILY, 10, "bold")           # 버튼 라벨
    CODE = (FAMILY_CODE, 10, "normal")      # 사이버 콘솔 텍스트
    A4_TEXT = (FAMILY, 10, "normal")        # 기안문


# ==========================================
# 3. 레이아웃 & 간격 규격
# ==========================================
class Spacing:
    GRID_UNIT = 8
    PAD_XS = 4
    PAD_SM = 8
    PAD_MD = 12
    PAD_LG = 16
    PAD_XL = 24

    SIDEBAR_WIDTH = 230
    SIDEBAR_COLLAPSED_WIDTH = 56
    HEADER_HEIGHT = 60

    MIN_WINDOW_WIDTH = 1180
    MIN_WINDOW_HEIGHT = 760
