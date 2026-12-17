# -*- coding: utf-8 -*-
"""모두의 에듀파인 & 나이스 스마트 데스크톱 - 진입점 (main.py)
"""
import os
import sys
from pathlib import Path

# PyInstaller 환경에서의 TCL/TK 및 DLL 탐색 경로 초기화
if getattr(sys, "frozen", False):
    base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    try:
        os.add_dll_directory(base_dir)
    except Exception:
        pass
    for tcl_sub in ["_tkinter_data/tcl8.6", "tcl/tcl8.6", "tcl8.6"]:
        tcl_path = os.path.join(base_dir, tcl_sub)
        if os.path.exists(tcl_path):
            os.environ["TCL_LIBRARY"] = tcl_path
            break
    for tk_sub in ["_tkinter_data/tk8.6", "tk/tk8.6", "tk8.6"]:
        tk_path = os.path.join(base_dir, tk_sub)
        if os.path.exists(tk_path):
            os.environ["TK_LIBRARY"] = tk_path
            break

# 고해상도(DPI) 선명도 처리 - 안전한 폴백
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from dashboard_ui.main_window import run_app

if __name__ == "__main__":
    run_app()
