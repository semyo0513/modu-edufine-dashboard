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

import fnmatch

# ── exe에 넣을 데이터 폴더 ──────────────────────────────────────
# 폴더를 통째로 넣지 않고 파일을 하나씩 모으면서 개인정보·비밀 값이 든 파일은 뺀다.
# (HTML 웹앱 3종은 templates/webapps 안에 있고, 앱도 그곳을 먼저 찾는다.)
spec_dir = os.path.abspath(SPECPATH)
DATA_DIRS = ["templates", "automation_scripts", "webview_lib"]

# 빼는 폴더 (이름이 같으면 어느 깊이에 있어도 제외)
EXCLUDE_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "build", "dist",
    "캡처", "출력", "NPKI",
}
# 빼는 파일 (파일 이름 기준 패턴)
EXCLUDE_FILES = [
    # 실제 교사 성명·나이스 ID가 든 시간표
    "전체_교사_시간표.*",
    # 비밀 값·개인 설정
    ".env", "config.json", "teacher_config.json", "oauth_client.json",
    "token*.json", "credentials*.json", "*.p12", "*.pfx", "*.key", "*.pem",
    # 학생·학교 정보가 들 수 있는 작업 결과물
    "우리반명단.txt", "나의결재선.json", "결재선.json", "결재선_*.json",
    "공문.json", "공문_*.json", "품의.json", "품의_*.json",
    "우리학교_*.md", "작업기록.md", "verify_result.json", "dump_*.html",
    "*.log", "*.png", "*.jpg", "*.hwp", "*.hwpx", "*.pdf", "*.xlsx",
    # 파이썬 캐시
    "*.pyc", "*.pyo",
]
# 위 패턴에 걸려도 넣어야 하는 기본 양식 (src 기준 상대 경로)
ALWAYS_INCLUDE = {
    os.path.join("templates", "학생명렬표_기본양식.csv"),
}


def _is_excluded(name):
    return any(fnmatch.fnmatch(name, pat) for pat in EXCLUDE_FILES)


def collect_data_files(top):
    found = []
    root_abs = os.path.join(spec_dir, top)
    for root, dirs, files in os.walk(root_abs):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        rel_dir = os.path.relpath(root, spec_dir)
        for f in files:
            rel = os.path.join(rel_dir, f)
            if rel not in ALWAYS_INCLUDE and _is_excluded(f):
                continue
            found.append((os.path.join(root, f), rel_dir))
    return found


extra_datas = []
for top in DATA_DIRS:
    extra_datas += collect_data_files(top)

# 빌드 로그에 무엇이 빠졌는지 남긴다
print(f"[spec] 데이터 파일 {len(extra_datas)}개 포함 (제외 규칙 적용)")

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
