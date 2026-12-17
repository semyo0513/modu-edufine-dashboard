# -*- coding: utf-8 -*-
"""업무 자동화 런처 모듈 (automation_launcher.py)
- neis-automation-kit 의 핵심 자동화 엔진 통합 호출
- 나이스 복무(조퇴/외출/지각/연가/병가/41조연수) 자동 신청 및 상신
- 나이스 출결 관리 및 월마감(일마감/월마감/PDF/엑셀 다운로드)
- 에듀파인 품의 자동화(목록 열기, 화면 채우기, 저장, 결재올림) 및 물품 검수
- 학교 밖 원격지원(EVPN) 연결/해제/핑 테스트
- PyInstaller exe 및 개발 환경 모두에서 완벽한 경로 탐색
"""
from datetime import datetime
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable

# 환경 변수 준비
ENV = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
NO_WINDOW = 0x08000000


def get_kit_dir() -> Path:
    """나이스/에듀파인 자동화 스크립트 디렉토리 절대 경로 탐색 (모두의에듀파인_대시보드 내부 우선)"""
    dashboard_root = Path(__file__).resolve().parent.parent
    candidates = [
        # 1순위: 모두의에듀파인_대시보드 내부 automation_scripts (수정본 독립 저장 위치)
        dashboard_root / "automation_scripts",
        Path(sys.executable).parent / "automation_scripts",
        Path(r"d:\안티그래비티\7.업무포탈\모두의 에듀파인\모두의에듀파인_대시보드\automation_scripts"),
        Path(r"d:\안티그래비티\7.업무포탈\모두의 에듀파인\automation_scripts"),
        # 2순위: 외부 기개발 프로그램 (폴백)
        Path(r"d:\안티그래비티\7.업무포탈\모두의 에듀파인\기개발 프로그램\neis-automation-kit"),
        Path(sys.executable).parent / "기개발 프로그램" / "neis-automation-kit",
        Path.cwd() / "기개발 프로그램" / "neis-automation-kit",
        dashboard_root.parent / "기개발 프로그램" / "neis-automation-kit",
    ]
    for c in candidates:
        if c.exists() and (c / "month_close.py").exists():
            return c
    return candidates[0]


def get_python_exe() -> str:
    """Playwright 및 엔진 구동이 가능한 가상환경 파이썬 인터프리터 경로 탐색"""
    kit = get_kit_dir()
    candidates = [
        kit / ".venv" / "Scripts" / "python.exe",
        Path(r"d:\안티그래비티\7.업무포탈\모두의 에듀파인\기개발 프로그램\neis-automation-kit\.venv\Scripts\python.exe"),
        Path(r"C:\miniforge3\python.exe"),
        Path(sys.executable).with_name("python.exe"),
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    return "python"


def is_automation_ready() -> bool:
    """엔진 및 파이썬 환경 준비 상태 확인"""
    kit = get_kit_dir()
    engine = kit / "widget" / "바로가기_엔진.py"
    py = get_python_exe()
    return engine.exists() and (Path(py).exists() or py == "python")


def _run_generic_script(
    script_rel_path: str,
    args: List[str],
    desc: str,
    on_status: Optional[Callable[[str], None]] = None,
    on_finish: Optional[Callable[[bool, str], None]] = None,
):
    """지정 스크립트를 비동기로 실행하고 콘솔 출력을 모니터링하는 범용 실행기"""
    kit = get_kit_dir()
    script_file = kit / script_rel_path
    py_exe = get_python_exe()

    if not script_file.exists():
        msg = f"스크립트 파일을 찾을 수 없습니다: {script_file}"
        if on_status:
            on_status(msg)
        if on_finish:
            on_finish(False, msg)
        return None

    cmd = [py_exe, "-X", "utf8", str(script_file)] + args

    def _worker():
        last_line = ""
        success = False
        try:
            if on_status:
                on_status(f"[{desc}] 작업 시작...")

            p = subprocess.Popen(
                cmd,
                cwd=str(kit),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=NO_WINDOW if os.name == "nt" else 0,
                env=ENV,
            )

            if p.stdout:
                for line in p.stdout:
                    clean = line.strip()
                    if not clean:
                        continue
                    last_line = clean
                    if on_status:
                        on_status(clean)

            ret = p.wait()
            success = (ret == 0)
            if on_finish:
                on_finish(success, last_line if last_line else ("성공" if success else "실패"))

        except Exception as e:
            err = f"실행 중 오류: {str(e)}"
            if on_status:
                on_status(err)
            if on_finish:
                on_finish(False, err)

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t


# ============================================================
# 1. 나이스 / 에듀파인 기본 바로가기 (바로가기_엔진.py)
# ============================================================
def run_async_engine(site: str, action: str, on_status: Optional[Callable[[str], None]] = None, on_finish: Optional[Callable[[bool, str], None]] = None):
    kit = get_kit_dir()
    engine = kit / "widget" / "바로가기_엔진.py"
    py_exe = get_python_exe()

    if not engine.exists():
        msg = f"엔진 파일을 찾을 수 없습니다: {engine}"
        if on_status:
            on_status(msg)
        if on_finish:
            on_finish(False, msg)
        return None

    cmd = [py_exe, str(engine), site, action]

    def _worker():
        last_step = "시작 중..."
        success = False
        try:
            if on_status:
                on_status(f"{site.upper()} {action} 자동 로그인 시작...")

            p = subprocess.Popen(
                cmd,
                cwd=str(kit),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=NO_WINDOW if os.name == "nt" else 0,
                env=ENV
            )

            if p.stdout:
                for line in p.stdout:
                    clean = line.strip()
                    if not clean:
                        continue
                    if clean.startswith("STEP "):
                        last_step = clean[5:]
                        if on_status:
                            on_status(last_step)
                    elif clean.startswith("READY"):
                        success = True
                        if on_status:
                            on_status("로그인 및 페이지 열기 완료 ✅")
                    elif clean.startswith("FAIL "):
                        last_step = clean[5:]
                        if on_status:
                            on_status(f"실패: {last_step}")

            ret = p.wait()
            if ret == 0 or success:
                if on_finish:
                    on_finish(True, "성공적으로 열었습니다.")
            else:
                if on_finish:
                    on_finish(False, last_step)

        except Exception as e:
            err = f"실행 중 오류: {str(e)}"
            if on_status:
                on_status(err)
            if on_finish:
                on_finish(False, err)

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t


def launch_neis_open(on_status=None, on_finish=None):
    return run_async_engine("neis", "open", on_status, on_finish)

def launch_edufine_main(on_status=None, on_finish=None):
    return run_async_engine("edufine", "main", on_status, on_finish)

def launch_edufine_doc(on_status=None, on_finish=None):
    return run_async_engine("edufine", "open", on_status, on_finish)

def launch_edufine_cnrs(on_status=None, on_finish=None):
    return run_async_engine("edufine", "cnrs", on_status, on_finish)

def launch_gyodetong_open(on_status=None, on_finish=None):
    """교데통(교육데이터통합포털 https://gne.edmgr.kr/taskPotlMain) 자동 로그인 및 화면 열기"""
    return run_async_engine("gyodetong", "open", on_status, on_finish)

def launch_warm_sessions(on_status=None):
    run_async_engine("neis", "warm", on_status)
    run_async_engine("edufine", "warm", on_status)


# ============================================================
# 2. 나이스 복무 자동 신청 & 상신 (main_bokmu.py)
# ============================================================
def launch_bokmu(
    bokmu_type: str,
    target_date: str,
    start_time: str,
    end_time: str,
    reason: str,
    contact: str = "",
    approval_line: str = "",
    dry_run: bool = False,
    on_status: Optional[Callable[[str], None]] = None,
    on_finish: Optional[Callable[[bool, str], None]] = None,
):
    """조퇴, 외출, 지각, 연가, 병조퇴, 병가, 41조연수 등 나이스 복무 자동 신청"""
    if not contact or not contact.strip():
        contact = "010-1234-5678"

    if not approval_line or not approval_line.strip():
        approval_line = "기본결재선"

    # teacher_config.json contact 및 approval_line 키 동기화 보장
    teacher_cfg_file = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "neis-automation" / "teacher_config.json"
    if teacher_cfg_file.exists():
        try:
            cfg = json.loads(teacher_cfg_file.read_text(encoding="utf-8"))
            cfg["contact"] = contact.strip()
            cfg["approval_line"] = approval_line.strip()
            teacher_cfg_file.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    args = [
        "--type", bokmu_type,
        "--date", target_date,
        "--start", start_time,
        "--end", end_time,
        "--reason", reason,
        "--contact", contact.strip(),
        "--approval-line", approval_line.strip(),
    ]
    if dry_run:
        args.append("--dry-run")
    return _run_generic_script("main_bokmu.py", args, f"복무 신청({bokmu_type})", on_status, on_finish)


# ============================================================
# 3. 나이스 출결 관리 및 학생 일괄 자동 입력
# ============================================================
def launch_chulgyeol(
    target_date: str,
    attendance_items: List[Dict[str, Any]],
    dry_run: bool = False,
    on_status: Optional[Callable[[str], None]] = None,
    on_finish: Optional[Callable[[bool, str], None]] = None,
):
    """나이스 학생 출결 일괄 자동 입력기 실행 (batch_attendance.py)
    1) 일자 설정 및 조회
    2) 마감 셀 클릭 및 팝업 (구분/종류/사유) 입력
    3) 지각/조퇴/결과 교시 클릭 또는 결석 종례 클릭
    4) 저장
    """
    tmp_dir = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "neis-automation" / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_json = tmp_dir / f"batch_attend_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    
    with open(tmp_json, "w", encoding="utf-8") as f:
        json.dump(attendance_items, f, ensure_ascii=False, indent=2)

    args = ["--date", target_date, "--data", str(tmp_json)]
    if dry_run:
        args.append("--dry-run")

    return _run_generic_script(
        "batch_attendance.py",
        args,
        f"학생 출결 일괄 입력({target_date}, {len(attendance_items)}명)",
        on_status,
        on_finish,
    )


def launch_month_close(
    year_month: str,
    do_close: bool = False,
    do_download: bool = True,
    force: bool = False,
    on_status: Optional[Callable[[str], None]] = None,
    on_finish: Optional[Callable[[bool, str], None]] = None,
):
    """나이스 출결 월마감 (일마감 일괄 처리, 월마감 확정, PDF/엑셀 출력물 다운로드)"""
    args = [year_month]
    if do_close:
        args.append("--close")
    if do_download:
        args.append("--download")
    if force:
        args.append("--force")
    return _run_generic_script("month_close.py", args, f"출결 월마감({year_month})", on_status, on_finish)


# ============================================================
# 4. K-에듀파인 지출품의 (edufine_punui.py) & 물품 검수 (edufine_inspect.py)
# ============================================================
def launch_punui(
    action: str = "열기",
    punui_dict: Optional[Dict[str, Any]] = None,
    do_save: bool = False,
    do_submit: bool = False,
    on_status: Optional[Callable[[str], None]] = None,
    on_finish: Optional[Callable[[bool, str], None]] = None,
):
    """에듀파인 지출품의 목록 열기, 읽기, 또는 품의.json 작성 후 자동 채우기/상신"""
    kit = get_kit_dir()
    args = [action]

    if action == "채우기" and punui_dict:
        punui_json_path = kit / "품의.json"
        try:
            punui_json_path.write_text(json.dumps(punui_dict, ensure_ascii=False, indent=2), encoding="utf-8")
            args.append("품의.json")
            if do_save:
                args.append("--저장")
            if do_submit:
                args.append("--결재요청")
        except Exception as e:
            if on_finish:
                on_finish(False, f"품의 파일 생성 오류: {e}")
            return None

    return _run_generic_script("edufine_punui.py", args, f"에듀파인 품의({action})", on_status, on_finish)


def launch_inspect(
    do_register: bool = False,
    on_status: Optional[Callable[[str], None]] = None,
    on_finish: Optional[Callable[[bool, str], None]] = None,
):
    """에듀파인 물품 검사검수요청 목록 조회 또는 일괄 등록"""
    args = []
    if do_register:
        args.append("--go")
    return _run_generic_script("edufine_inspect.py", args, "물품 검사검수", on_status, on_finish)


# ============================================================
# 5. 학교 밖 EVPN 원격지원 (evpn.py)
# ============================================================
def launch_evpn(
    action: str = "status",
    on_status: Optional[Callable[[str], None]] = None,
    on_finish: Optional[Callable[[bool, str], None]] = None,
):
    """학교 밖 원격근무를 위한 AXGATE EVPN 상태 점검, 연결, 해제, 핑 테스트"""
    args = []
    if action in ("connect", "disconnect", "ping", "setup", "install"):
        args.append(action)
    elif action.startswith("setup"):
        args.extend(action.split())
    return _run_generic_script("evpn.py", args, f"EVPN({action})", on_status, on_finish)


def load_approval_lines() -> List[Dict[str, Any]]:
    """저장된 결재선 목록 불러오기 (나의결재선.json)"""
    kit = get_kit_dir()
    json_path = kit / "나의결재선.json"
    if not json_path.exists():
        return []
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        elif isinstance(data, dict):
            return [{"name": k, "lines": v} for k, v in data.items()]
    except Exception:
        pass
    return []
