# -*- coding: utf-8 -*-
"""
모두의 복붙 (창순기획) - 나이스 생활기록부 엑셀 복사/붙여넣기 자동화 매크로 엔진
- 엑셀 클립보드(\t, \n) 자동 파싱
- PyAutoGUI 기반 키보드 이벤트 시뮬레이션 (Ctrl+V, Tab, Down 등)
- Keyboard / ESC 긴급 중단 (Kill Switch)
- 3초 카운트다운 및 실시간 진행률 콜백
"""

import time
import threading
from typing import List, Dict, Any, Callable, Optional
import pyperclip

try:
    import pyautogui
    pyautogui.FAILSAFE = True  # 마우스를 모니터 모서리로 이동하면 비상 중단
except ImportError:
    pyautogui = None

try:
    import keyboard
except ImportError:
    keyboard = None


class BokbutEngine:
    """나이스 생기부 엑셀 데이터 자동 붙여넣기 매크로 엔진"""

    def __init__(self):
        self.raw_data: List[List[str]] = []
        self.is_running = False
        self._stop_requested = False
        self._worker_thread: Optional[threading.Thread] = None

    def parse_clipboard(self, text: Optional[str] = None) -> List[List[str]]:
        """클립보드 또는 전달받은 텍스트에서 엑셀 복사 데이터(\\t, \\n)를 파싱"""
        if text is None:
            try:
                text = pyperclip.paste()
            except Exception as e:
                text = ""

        if not text or not text.strip():
            self.raw_data = []
            return []

        rows: List[List[str]] = []
        # 줄바꿈 정규화
        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        for line in lines:
            if not line.strip() and not line:
                continue
            # 탭(\t) 구분자로 열 분리
            cols = [col.strip() for col in line.split("\t")]
            # 모든 열이 비어있는 행은 제외
            if any(cols):
                rows.append(cols)

        self.raw_data = rows
        return rows

    def get_summary(self) -> Dict[str, Any]:
        """현재 로드된 데이터 통계 요약"""
        if not self.raw_data:
            return {
                "total_rows": 0,
                "max_cols": 0,
                "total_cells": 0,
                "is_empty": True
            }
        total_rows = len(self.raw_data)
        max_cols = max(len(r) for r in self.raw_data)
        total_cells = sum(len(r) for r in self.raw_data)
        return {
            "total_rows": total_rows,
            "max_cols": max_cols,
            "total_cells": total_cells,
            "is_empty": False
        }

    def start_macro(
        self,
        tab_count: int = 1,
        use_down: bool = False,
        mode: str = "TAB",
        delay_sec: float = 0.3,
        countdown_sec: int = 3,
        on_tick: Optional[Callable[[int], None]] = None,
        on_progress: Optional[Callable[[int, int, str], None]] = None,
        on_finished: Optional[Callable[[bool, str], None]] = None
    ) -> bool:
        """
        비동기 스레드로 매크로 실행 시작
        - tab_count: 복붙 후 Tab 키 누를 횟수 (기본값 1, 숫자 지정 가능)
        - use_down: True인 경우 Tab 대신 아래 방향키(Down) 1회 누름
        - mode: 다중 그리드 모드 등 보조 지정
        """
        if self.is_running:
            return False

        if not self.raw_data:
            if on_finished:
                on_finished(False, "붙여넣을 엑셀 데이터가 없습니다. 먼저 데이터를 불러오세요.")
            return False

        if pyautogui is None:
            if on_finished:
                on_finished(False, "pyautogui 라이브러리가 로드되지 않았습니다.")
            return False

        self.is_running = True
        self._stop_requested = False

        self._worker_thread = threading.Thread(
            target=self._run_macro_loop,
            args=(tab_count, use_down, mode, delay_sec, countdown_sec, on_tick, on_progress, on_finished),
            daemon=True
        )
        self._worker_thread.start()
        return True

    def stop_macro(self):
        """매크로 긴급 중지 요청"""
        self._stop_requested = True

    def _run_macro_loop(
        self,
        tab_count: int,
        use_down: bool,
        mode: str,
        delay_sec: float,
        countdown_sec: int,
        on_tick: Optional[Callable[[int], None]],
        on_progress: Optional[Callable[[int, int, str], None]],
        on_finished: Optional[Callable[[bool, str], None]]
    ):
        try:
            # 1. 카운트다운 단계 (사용자가 나이스 입력창 클릭할 여유 시간)
            for c in range(countdown_sec, 0, -1):
                if self._stop_requested or self._is_esc_pressed():
                    self.is_running = False
                    if on_finished:
                        on_finished(False, "사용자에 의해 시작 전 취소되었습니다.")
                    return
                if on_tick:
                    on_tick(c)
                time.sleep(1.0)

            if on_tick:
                on_tick(0)

            # 2. 실행 루프
            if mode != "MULTI_GRID":
                # 단일 열 순차 복붙 모드 (Tab N회 또는 Down)
                items_to_paste: List[str] = []
                for row in self.raw_data:
                    items_to_paste.append(row[0] if row else "")

                total = len(items_to_paste)
                for idx, text in enumerate(items_to_paste, start=1):
                    # 킬스위치 점검
                    if self._stop_requested or self._is_esc_pressed():
                        self.is_running = False
                        if on_finished:
                            on_finished(False, f"ESC 키 또는 긴급 중지 버튼으로 {idx-1}/{total}명 입력 후 중단되었습니다.")
                        return

                    if on_progress:
                        preview = (text[:25] + "...") if len(text) > 25 else text
                        on_progress(idx, total, preview)

                    # 클립보드에 현재 학생 내용 복사 후 붙여넣기
                    pyperclip.copy(text)
                    time.sleep(0.05)
                    pyautogui.hotkey("ctrl", "v")
                    time.sleep(delay_sec)

                    # 이동 키 입력 (사용자가 숫자로 지정한 탭 횟수 또는 아래 방향키)
                    if use_down:
                        pyautogui.press("down")
                    else:
                        cnt = max(1, tab_count)
                        for _ in range(cnt):
                            pyautogui.press("tab")
                            if cnt > 1:
                                time.sleep(0.04)

                    time.sleep(delay_sec)

            else:
                # 다중 열 그리드 모드
                total_cells = sum(len(r) for r in self.raw_data)
                curr_count = 0
                for r_idx, row in enumerate(self.raw_data):
                    col_len = len(row)
                    for c_idx, cell_text in enumerate(row):
                        curr_count += 1
                        if self._stop_requested or self._is_esc_pressed():
                            self.is_running = False
                            if on_finished:
                                on_finished(False, f"긴급 중단되었습니다. (진행: {curr_count-1}/{total_cells}셀)")
                            return

                        if on_progress:
                            preview = (cell_text[:20] + "...") if len(cell_text) > 20 else cell_text
                            on_progress(curr_count, total_cells, f"[{r_idx+1}행 {c_idx+1}열] {preview}")

                        pyperclip.copy(cell_text)
                        time.sleep(0.05)
                        pyautogui.hotkey("ctrl", "v")
                        time.sleep(delay_sec)

                        # 마지막 열이 아니면 지정된 탭 횟수, 마지막 열이면 아래로 이동
                        if c_idx < col_len - 1:
                            for _ in range(max(1, tab_count)):
                                pyautogui.press("tab")
                                time.sleep(0.03)
                        else:
                            pyautogui.press("down")
                            time.sleep(0.05)
                            pyautogui.press("home")
                        time.sleep(delay_sec)

            self.is_running = False
            if on_finished:
                on_finished(True, f"성공! 총 {len(self.raw_data)}명(건)의 데이터 입력이 완료되었습니다.")

        except Exception as e:
            self.is_running = False
            if on_finished:
                on_finished(False, f"매크로 실행 중 오류가 발생했습니다: {e}")

    def _is_esc_pressed(self) -> bool:
        """키보드 ESC 키가 눌렸는지 감지 (글로벌 킬스위치)"""
        if keyboard is None:
            return False
        try:
            return keyboard.is_pressed("esc")
        except Exception:
            return False


# 테스트용 생기부 샘플 데이터 제공
SAMPLE_BOKBUT_DATA = (
    "1\t김민준\t매사에 솔선수범하고 학급 규칙을 준수하며 모둠 활동 시 갈등을 조율하는 소통 능력이 뛰어남.\n"
    "2\t이서연\t호기심과 탐구력이 풍부하여 수업 시간 질문이 활발하며 과학적 사고력이 돋보임.\n"
    "3\t박도윤\t예의가 바르고 온화한 성품으로 급우들을 배려하며 성실하게 학급 1인1역을 수행함.\n"
    "4\t정하은\t자기주도적 학습 태도가 잘 형성되어 있으며 창의적인 아이디어를 적극적으로 제안함.\n"
    "5\t최시우\t체육 활동에 열정적으로 참여하며 협동심이 높고 긍정적인 에너지로 학급 분위기를 밝게 이끎."
)
