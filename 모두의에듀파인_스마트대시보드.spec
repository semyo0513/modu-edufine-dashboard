# -*- mode: python ; coding: utf-8 -*-
import os
import sys

MINIFORGE_BIN = r"C:\miniforge3\Library\bin"
MINIFORGE_LIB = r"C:\miniforge3\Library\lib"

# Miniforge 환경 필수 DLL 번들링
extra_binaries = []
dll_names = [
    "tcl86t.dll",
    "tk86t.dll",
    "libssl-3-x64.dll",
    "libcrypto-3-x64.dll",
    "ffi-8.dll",
    "libexpat.dll",
    "libbz2.dll",
    "liblzma.dll",
    "zlib.dll",
    "vcruntime140.dll",
    "msvcp140.dll",
]

for name in dll_names:
    full_p = os.path.join(MINIFORGE_BIN, name)
    if os.path.exists(full_p):
        extra_binaries.append((full_p, "."))

extra_datas = [
    ("templates", "templates"),
    ("automation_scripts", "automation_scripts"),
    ("webview_lib", "webview_lib"),
]

# HTML 웹앱 원본 파일 번들링 (모두의툴킷, 모두의룰렛, 모두의 자리뽑기)
spec_dir = os.path.abspath(r"D:\안티그래비티\7.업무포탈\모두의 에듀파인\모두의에듀파인_대시보드")
parent_ws = os.path.dirname(spec_dir)

for html_name in ["모두의툴킷.html", "모두의룰렛.html"]:
    hp = os.path.join(parent_ws, html_name)
    if os.path.exists(hp):
        extra_datas.append((hp, "."))

seat_dir = os.path.join(parent_ws, "모두의 자리뽑기")
if os.path.exists(seat_dir):
    extra_datas.append((seat_dir, "모두의 자리뽑기"))

# Tcl/Tk 라이브러리 스크립트 디렉토리 번들링
tcl_lib_dir = os.path.join(MINIFORGE_LIB, "tcl8.6")
tk_lib_dir = os.path.join(MINIFORGE_LIB, "tk8.6")

if os.path.exists(tcl_lib_dir):
    extra_datas.append((tcl_lib_dir, "_tkinter_data/tcl8.6"))
    extra_datas.append((tcl_lib_dir, "tcl/tcl8.6"))
    extra_datas.append((tcl_lib_dir, "tcl8.6"))

if os.path.exists(tk_lib_dir):
    extra_datas.append((tk_lib_dir, "_tkinter_data/tk8.6"))
    extra_datas.append((tk_lib_dir, "tk/tk8.6"))
    extra_datas.append((tk_lib_dir, "tk8.6"))

a = Analysis(
    ['main.py'],
    pathex=[MINIFORGE_BIN],
    binaries=extra_binaries,
    datas=extra_datas,
    hiddenimports=[
        'tkinter',
        'tkinter.ttk',
        'tkinter.filedialog',
        'tkinter.messagebox',
        'tkinter.simpledialog',
        'openpyxl',
        'keyring',
        'keyring.backends',
        'keyring.backends.Windows',
        'keyring.backends.chainer',
        'win32ctypes',
        'win32ctypes.core',
        'jaraco.classes',
        'jaraco.context',
        'jaraco.functools',
        'more_itertools',
        'dashboard_ui.modu_briefing_view',
        'dashboard_ui.modu_dialogs',
        'dashboard_ui.jarvis_anim',
        'dashboard_ui.obsidian_graph',
        'dashboard_ui.modu_timetable_dialogs',
        'dashboard_core.timetable_system',
        'dashboard_core.credential_manager',
        'pymupdf',
        'fitz',
        'pypdf',
        'win32com',
        'win32com.client',
        'dashboard_core.pdf_toolkit_engine',
        'dashboard_core.hwp_automation_engine',
        'dashboard_core.teacher_toolkit_engine',
        'dashboard_ui.page_pdf_toolkit',
        'dashboard_ui.page_hwp_automation',
        'dashboard_ui.page_teacher_toolkit',
        'dashboard_ui.toolkit_modals',
        'dashboard_core.hakffice_engine',
        'dashboard_ui.page_hakffice',
        'pystray',
        'pystray._win32',
        'PIL',
        'PIL.Image',
        'PIL.ImageDraw',
        'clr',
        'pythonnet',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='모두의에듀파인_스마트대시보드',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
