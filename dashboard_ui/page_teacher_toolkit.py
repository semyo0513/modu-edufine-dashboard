# -*- coding: utf-8 -*-
"""모두의 대시보드 - 교사용 스마트 툴킷 & 자리배치 & 경기장 (page_teacher_toolkit.py)
기존의 검증된 원본 시스템(모두의 자리뽑기, 모두의 룰렛, 모두의 툴킷)을 대시보드 내부에
최적화하여 임베디드 Edge WebView2로 100% 원본 그대로 내장합니다.

새로운 별도 창을 띄우지 않고, 대시보드 창 내부에서 즉시 부드럽게 렌더링됩니다.

탭 구성:
1. 🪑 모두의 자리뽑기 (창순기획 교실 좌석배치 & 3D 룰렛 추첨 원본 시스템)
2. 🏎️ 모두의 룰렛 & 경기장 (익스트림 핀볼 레이싱, 회전 룰렛, 사다리타기 원본 물리 엔진)
3. 🧰 모두의 툴킷 (23종 올인원 교직 도구: 타이머, 시계, 소음계, 판서, QR 등)
"""

import os
import sys
import subprocess
import webbrowser
import tkinter as tk
from tkinter import ttk, messagebox
from typing import List, Dict, Any, Optional

from .design_tokens import Colors, Fonts, Spacing
from .components import CardFrame, PrimaryButton, SecondaryButton, GhostButton, ToastNotification
from dashboard_core import student_manager

# =============================================================================
# WebView2 및 WinForms 동적 바인딩 로더
# =============================================================================
_WEBVIEW2_AVAILABLE = False
WinForms = None
WebView2 = None
Size = None
Point = None
Uri = None
_user32 = None

def _init_webview2() -> bool:
    global _WEBVIEW2_AVAILABLE, WinForms, WebView2, Size, Point, Uri, _user32
    if _WEBVIEW2_AVAILABLE:
        return True

    import ctypes
    _user32 = ctypes.windll.user32

    # 번들 및 로컬 라이브러리 디렉토리 탐색
    base_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(base_dir, "..", "webview_lib"),
        os.path.join(base_dir, "webview_lib"),
        getattr(sys, "_MEIPASS", ""),
        os.path.join(getattr(sys, "_MEIPASS", ""), "webview_lib") if hasattr(sys, "_MEIPASS") else "",
        r"C:\Users\경남교육청\AppData\Roaming\Python\Python312\site-packages\webview\lib",
    ]

    for d in candidates:
        if not d or not os.path.exists(d):
            continue
        core_dll = os.path.join(d, "Microsoft.Web.WebView2.Core.dll")
        winforms_dll = os.path.join(d, "Microsoft.Web.WebView2.WinForms.dll")
        if os.path.exists(core_dll) and os.path.exists(winforms_dll):
            try:
                import clr
                clr.AddReference(os.path.abspath(core_dll))
                clr.AddReference(os.path.abspath(winforms_dll))
                clr.AddReference("System.Windows.Forms")
                clr.AddReference("System.Drawing")

                import System.Windows.Forms as _wf
                from Microsoft.Web.WebView2.WinForms import WebView2 as _wv2
                from System.Drawing import Size as _sz, Point as _pt
                from System import Uri as _uri

                WinForms = _wf
                WebView2 = _wv2
                Size = _sz
                Point = _pt
                Uri = _uri

                _WEBVIEW2_AVAILABLE = True
                return True
            except Exception as ex:
                print("WebView2 DLL 로드 시도 중 참고:", ex)

    return False

# 초기화 시도
_init_webview2()


# =============================================================================
# HTML 파일 경로 탐색 및 Edge 앱 모드 헬퍼
# =============================================================================
def _find_edge_path() -> Optional[str]:
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None

def _resolve_tool_paths() -> Dict[str, str]:
    """내부 번들 리소스(templates/webapps/) 우선 탐색 및 자동 경로 해석"""
    if getattr(sys, "frozen", False):
        bundle_root = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    else:
        bundle_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

    webapps_dir = os.path.join(bundle_root, "templates", "webapps")
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    parent_dir = os.path.abspath(os.path.join(base_dir, ".."))

    # 1. 모두의 자리뽑기
    seating_paths = [
        os.path.join(webapps_dir, "모두의 자리뽑기", "index.html"),
        os.path.join(bundle_root, "모두의 자리뽑기", "index.html"),
        os.path.join(base_dir, "모두의 자리뽑기", "index.html"),
        os.path.join(parent_dir, "모두의 자리뽑기", "index.html"),
    ]
    seating_path = next((p for p in seating_paths if os.path.exists(p)), seating_paths[0])

    # 2. 모두의 룰렛
    roulette_paths = [
        os.path.join(webapps_dir, "모두의룰렛.html"),
        os.path.join(bundle_root, "모두의룰렛.html"),
        os.path.join(base_dir, "모두의룰렛.html"),
        os.path.join(parent_dir, "모두의룰렛.html"),
    ]
    roulette_path = next((p for p in roulette_paths if os.path.exists(p)), roulette_paths[0])

    # 3. 모두의 툴킷
    toolkit_paths = [
        os.path.join(webapps_dir, "모두의툴킷.html"),
        os.path.join(bundle_root, "모두의툴킷.html"),
        os.path.join(base_dir, "모두의툴킷.html"),
        os.path.join(parent_dir, "모두의툴킷.html"),
    ]
    toolkit_path = next((p for p in toolkit_paths if os.path.exists(p)), toolkit_paths[0])

    return {
        "seating": os.path.abspath(seating_path),
        "roulette": os.path.abspath(roulette_path),
        "toolkit": os.path.abspath(toolkit_path),
    }


# =============================================================================
# 교사용 스마트 툴킷 메인 뷰 (PageTeacherToolkit)
# =============================================================================
class PageTeacherToolkit(tk.Frame):
    """모두의 자리뽑기, 모두의 룰렛, 모두의 툴킷을 대시보드 내부에 최적화하여 내장한 메인 뷰"""

    def __init__(self, parent: tk.Widget):
        super().__init__(parent, bg=Colors.BG)
        self.paths = _resolve_tool_paths()
        self.wv_forms: List[Any] = []
        self.wv_controls: List[Any] = []
        self.containers: List[tk.Frame] = []
        self._pump_active = True
        self.current_tab_index = 0

        self._build_ui()
        self._start_pump_loop()

    def _build_ui(self):
        # 1. 상단 네비게이션 탭 (Notebook)
        style = ttk.Style()
        style.configure("Toolkit.TNotebook", background=Colors.BG, borderwidth=0)
        style.configure("Toolkit.TNotebook.Tab", padding=[16, 8], font=Fonts.BODY_BOLD)

        self.notebook = ttk.Notebook(self, style="Toolkit.TNotebook")
        self.notebook.pack(fill="both", expand=True, padx=8, pady=6)

        # 탭 1: 🪑 모두의 자리뽑기 (창순기획 원본)
        self.tab_seating = tk.Frame(self.notebook, bg=Colors.BG)
        self.notebook.add(self.tab_seating, text=" 🪑 모두의 자리뽑기 (창순기획 원본) ")
        self._setup_tab_content(
            parent_tab=self.tab_seating,
            tab_id="seating",
            title="🪑 모두의 자리뽑기 (교실 좌석배치 & 룰렛 자리뽑기 시스템)",
            desc="창순기획 원본 시스템 - 제외석/통로 클릭 토글, 학생 고정석, 짝꿍 분리/배려 규칙, 룰렛 자리추첨, 히스토리 저장",
            file_path=self.paths["seating"],
            tab_index=0
        )

        # 탭 2: 🏎️ 모두의 룰렛 & 경기장
        self.tab_roulette = tk.Frame(self.notebook, bg=Colors.BG)
        self.notebook.add(self.tab_roulette, text=" 🏎️ 모두의 룰렛 · 레이스 · 핀볼 · 사다리 ")
        self._setup_tab_content(
            parent_tab=self.tab_roulette,
            tab_id="roulette",
            title="🏎️ 모두의 룰렛 & 경기장 (사이버 레이스 · 퀀텀 룰렛 · 네온 핀볼 · 홀로그램 사다리)",
            desc="모두의룰렛 원본 물리 시뮬레이션 엔진 - 3D 네온 레이스, 핀볼 추첨, 사다리타기, 회전 룰렛",
            file_path=self.paths["roulette"],
            tab_index=1
        )

        # 탭 3: 🧰 모두의 툴킷
        self.tab_toolkit = tk.Frame(self.notebook, bg=Colors.BG)
        self.notebook.add(self.tab_toolkit, text=" 🧰 모두의 툴킷 (23종 도구 모음) ")
        self._setup_tab_content(
            parent_tab=self.tab_toolkit,
            tab_id="toolkit",
            title="🧰 모두의 툴킷 (23종 교직 올인원 스마트 툴킷)",
            desc="타이머, 대형 시계, 소음측정기, 전자칠판 판서, 주사위/동전, 스코어보드, QR코드, 미세먼지 등 23가지 도구 원본",
            file_path=self.paths["toolkit"],
            tab_index=2
        )

        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

    def select_tab(self, tab_index: int):
        """특정 탭 선택"""
        try:
            self.notebook.select(tab_index)
            self._update_visibility()
        except Exception:
            pass

    def on_show(self):
        """대시보드에서 이 페이지로 전환되었을 때 활성 탭 뷰 복구"""
        self.after(50, self._update_visibility)

    def on_hide(self):
        """다른 페이지로 전환되었을 때 모든 내장 웹뷰 숨김 (화면 간섭 방지)"""
        for f in self.wv_forms:
            if f and not getattr(f, "IsDisposed", False):
                try:
                    f.Visible = False
                except Exception:
                    pass

    def _setup_tab_content(self, parent_tab: tk.Frame, tab_id: str, title: str, desc: str, file_path: str, tab_index: int):
        """각 탭별 상단 제어 HUD 툴바 및 내장 WebView2 영역 구성"""
        # 1. 상단 제어 HUD 툴바
        toolbar = tk.Frame(parent_tab, bg="#070D1A", padx=14, pady=8, highlightbackground=Colors.BORDER_CYAN, highlightthickness=1)
        toolbar.pack(fill="x", padx=6, pady=(6, 4))

        left_box = tk.Frame(toolbar, bg="#070D1A")
        left_box.pack(side="left", fill="x", expand=True)

        tk.Label(left_box, text=title, font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg="#070D1A").pack(anchor="w")
        tk.Label(left_box, text=desc, font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#070D1A").pack(anchor="w", pady=(2, 0))

        # 우측 액션 버튼들
        right_box = tk.Frame(toolbar, bg="#070D1A")
        right_box.pack(side="right")

        GhostButton(
            right_box,
            text="👥 학생명단 주입/복사",
            command=lambda tid=tab_id, idx=tab_index: self._inject_or_copy_students(tid, idx)
        ).pack(side="right", padx=3)

        GhostButton(
            right_box,
            text="🔄 새로고침",
            command=lambda idx=tab_index: self._reload_webview(idx)
        ).pack(side="right", padx=3)

        GhostButton(
            right_box,
            text="🌐 새 창에서 크게 보기",
            command=lambda p=file_path: self._open_external_app(p)
        ).pack(side="right", padx=3)

        # 2. 임베디드 웹뷰 컨테이너
        container = tk.Frame(parent_tab, bg="#050811")
        container.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.containers.append(container)

        # WebView2 임베딩 실행
        if _WEBVIEW2_AVAILABLE and os.path.exists(file_path):
            try:
                self._embed_webview(container, file_path, tab_index)
            except Exception as ex:
                self._show_fallback_ui(container, file_path, str(ex))
        else:
            self._show_fallback_ui(container, file_path, "WebView2 초기화 대기 중")

    def _embed_webview(self, container: tk.Frame, file_path: str, tab_index: int):
        """Tkinter Frame의 Win32 HWND에 Edge WebView2 WinForms 컨트롤을 자식 윈도우로 직접 임베드"""
        container.update()
        hwnd = container.winfo_id()

        form = WinForms.Form()
        form.FormBorderStyle = getattr(WinForms.FormBorderStyle, "None")
        form.TopLevel = False

        wv = WebView2()
        wv.Dock = WinForms.DockStyle.Fill
        form.Controls.Add(wv)

        # Win32 SetParent 호출
        _user32.SetParent(int(form.Handle.ToInt64()), hwnd)

        # 크기 동기화 바인딩
        def on_resize(event):
            if form and not form.IsDisposed:
                form.Size = Size(max(10, event.width), max(10, event.height))

        container.bind("<Configure>", on_resize)

        # 초기 크기 및 표시 설정
        cur_w = max(400, container.winfo_width())
        cur_h = max(300, container.winfo_height())
        form.Size = Size(cur_w, cur_h)

        # 첫 번째 탭만 초기 표시, 나머지는 숨김
        form.Visible = (tab_index == 0)

        # HTML 로드 (절대 경로 URI)
        file_url = f"file:///{file_path.replace(os.sep, '/')}"
        wv.Source = Uri(file_url)

        self.wv_forms.append(form)
        self.wv_controls.append(wv)

    def _on_tab_changed(self, event=None):
        """탭 전환 시 현재 선택된 탭의 웹뷰만 보이도록 가시성 동기화"""
        try:
            self.current_tab_index = self.notebook.index(self.notebook.select())
        except Exception:
            self.current_tab_index = 0
        self._update_visibility()

    def _update_visibility(self):
        """현재 활성화된 탭의 폼만 표시하고 나머지는 숨김"""
        for i, form in enumerate(self.wv_forms):
            if form and not getattr(form, "IsDisposed", False):
                try:
                    form.Visible = (i == self.current_tab_index)
                    if form.Visible and i < len(self.containers):
                        c = self.containers[i]
                        w = max(10, c.winfo_width())
                        h = max(10, c.winfo_height())
                        form.Size = Size(w, h)
                except Exception:
                    pass

    def _reload_webview(self, idx: int):
        if idx < len(self.wv_controls) and self.wv_controls[idx]:
            try:
                self.wv_controls[idx].Reload()
                ToastNotification.show(self, "웹뷰를 새로고침했습니다.")
            except Exception:
                pass

    def _inject_or_copy_students(self, tab_id: str, tab_idx: int):
        """현재 학급 학생 명단을 웹앱 내부로 자동 주입하거나 클립보드에 복사"""
        students = student_manager.load_students()
        if not students:
            messagebox.showinfo("안내", "등록된 학급 학생 명단이 없습니다. 환경설정에서 학생 명단을 먼저 등록하세요.", parent=self)
            return

        names_list = [s.get("name", "") for s in students if s.get("name")]
        names_text = "\n".join(names_list)

        # 1. 클립보드 복사
        self.clipboard_clear()
        self.clipboard_append(names_text)

        # 2. 웹뷰 스크립트 실행을 통한 자동 입력 주입
        injected = False
        if tab_idx < len(self.wv_controls) and self.wv_controls[tab_idx]:
            wv = self.wv_controls[tab_idx]
            try:
                if tab_id == "seating":
                    # 모두의 자리뽑기 빠른 입력란에 주입
                    safe_text = names_text.replace("\\", "\\\\").replace("`", "\\`").replace("$", "\\$")
                    js = f"""
                    (function() {{
                        var ta = document.getElementById('quick-names');
                        if (ta) {{
                            ta.value = `{safe_text}`;
                            if (typeof importQuickNames === 'function') importQuickNames();
                        }}
                    }})();
                    """
                    wv.CoreWebView2.ExecuteScriptAsync(js)
                    injected = True
                elif tab_id == "roulette":
                    # 모두의 룰렛 참가자 텍스트란에 주입
                    safe_text = names_text.replace("\\", "\\\\").replace("`", "\\`").replace("$", "\\$")
                    js = f"""
                    (function() {{
                        var ta = document.getElementById('nTA');
                        if (ta) {{
                            ta.value = `{safe_text}`;
                            if (typeof updateInputs === 'function') updateInputs();
                        }}
                    }})();
                    """
                    wv.CoreWebView2.ExecuteScriptAsync(js)
                    injected = True
            except Exception:
                pass

        if injected:
            ToastNotification.show(self, f"학생 {len(names_list)}명 명단이 웹앱에 자동 입력되었으며, 클립보드에도 복사되었습니다!")
        else:
            ToastNotification.show(self, f"학생 {len(names_list)}명 명단이 클립보드에 복사되었습니다. (Ctrl+V로 붙여넣기 가능)")

    def _open_external_app(self, file_path: str):
        """필요한 경우 Edge 앱 모드 또는 기본 브라우저로 크게 열기"""
        if not os.path.exists(file_path):
            messagebox.showerror("파일 없음", f"파일을 찾을 수 없습니다: {file_path}", parent=self)
            return
        edge_exe = _find_edge_path()
        file_url = f"file:///{file_path.replace(os.sep, '/')}"
        if edge_exe:
            try:
                subprocess.Popen([edge_exe, f"--app={file_url}", "--window-size=1280,850"])
                return
            except Exception:
                pass
        webbrowser.open(file_url)

    def _show_fallback_ui(self, container: tk.Frame, file_path: str, reason: str):
        """임베디드 웹뷰 초기화 실패 시 나타나는 안전 허브"""
        card = CardFrame(container, padx=30, pady=40)
        card.pack(fill="both", expand=True, padx=20, pady=20)
        tk.Label(card, text="🌐 WEB APPLICATION LAUNCHER", font=Fonts.TITLE_PAGE, fg=Colors.PRIMARY, bg=card["bg"]).pack(pady=(10, 8))
        tk.Label(card, text=f"웹앱을 로컬 브라우저로 즉시 실행합니다.\n({reason})", font=Fonts.BODY, fg=Colors.TEXT, bg=card["bg"]).pack(pady=8)
        PrimaryButton(card, text="🌐 툴킷 바로 실행", command=lambda: webbrowser.open(f"file:///{file_path.replace(os.sep, '/')}")).pack(pady=15)

    def _start_pump_loop(self):
        """WinForms 이벤트 루프 가벼운 펌핑 (CPU 점유율 최적화: 50ms 주기)"""
        if not _WEBVIEW2_AVAILABLE:
            return
        def pump():
            if not self._pump_active:
                return
            try:
                WinForms.Application.DoEvents()
            except Exception:
                pass
            self.after(50, pump)
        self.after(50, pump)

    def destroy(self):
        self._pump_active = False
        for form in self.wv_forms:
            try:
                if form and not getattr(form, "IsDisposed", False):
                    form.Dispose()
            except Exception:
                pass
        super().destroy()
