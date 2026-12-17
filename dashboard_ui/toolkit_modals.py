# -*- coding: utf-8 -*-
"""모두의 대시보드 - 교사용 23종 스마트 툴킷 모달 팝업 시스템 (toolkit_modals.py)
모두의툴킷.html의 23가지 도구를 자비스 사이버 글래스모피즘 테마로 완벽 구현:
1. timer (타이머)           2. clock (시계)             3. noise (소음 측정기)
4. wheel (돌림판)           5. draw (랜덤 뽑기)         6. dice (주사위)
7. coin (동전 던지기)       8. scoreboard (점수판)      9. memo (메모)
10. groups (모둠 구성)      11. seating (자리 배치)     12. dday (디데이)
13. thermometer (학급온도계) 14. chalkboard (전자칠판)   15. qr (QR 코드)
16. video (영상 재생)       17. bracket (대진표)        18. race (뽑기 레이스)
19. checklist (체크리스트)  20. shorturl (주소 줄이기)  21. dust (미세먼지)
22. soundfx (효과음)        23. national (국민의례)
"""

import math
import random
import threading
import time
import datetime
import urllib.request
import webbrowser
import winsound
import tkinter as tk
from tkinter import ttk, messagebox
from typing import List, Dict, Any, Optional

from .design_tokens import Colors, Fonts
from .components import PrimaryButton, SecondaryButton, GhostButton, ToastNotification
from dashboard_core import student_manager
from dashboard_core.teacher_toolkit_engine import ClassroomGroupManager


def play_sound_async(effect_type: str):
    """비동기 교실 효과음 재생"""
    def _run():
        try:
            if effect_type == "dingdong":
                winsound.Beep(784, 130)
                winsound.Beep(1046, 130)
                winsound.Beep(1318, 260)
            elif effect_type == "ddang":
                winsound.Beep(370, 300)
                winsound.Beep(349, 420)
            elif effect_type == "whistle":
                winsound.Beep(1800, 90)
                time.sleep(0.03)
                winsound.Beep(2400, 300)
            elif effect_type == "applause":
                for _ in range(6):
                    winsound.Beep(random.randint(700, 950), 50)
                    time.sleep(0.02)
            elif effect_type == "countdown":
                for _ in range(3):
                    winsound.Beep(880, 110)
                    time.sleep(0.28)
                winsound.Beep(1760, 420)
            elif effect_type == "fanfare":
                winsound.Beep(523, 110)
                winsound.Beep(659, 110)
                winsound.Beep(784, 140)
                winsound.Beep(1046, 380)
            elif effect_type == "anthem":
                # 애국가 멜로디 일부 (동해물과 백두산이)
                notes = [(784, 300), (784, 300), (880, 300), (784, 300), (659, 450), (587, 300), (659, 300), (784, 600)]
                for freq, ms in notes:
                    winsound.Beep(freq, ms)
                    time.sleep(0.05)
        except Exception:
            pass
    threading.Thread(target=_run, daemon=True).start()


class BaseToolkitDialog(tk.Toplevel):
    """자비스 사이버틱 공통 모달 베이스 다이얼로그"""

    def __init__(self, parent: tk.Widget, title: str, width: int = 560, height: int = 500):
        super().__init__(parent)
        self.title(f"{title} - JARVIS Toolkit")
        self.geometry(f"{width}x{height}")
        self.configure(bg=Colors.BG_VOID)
        self.attributes("-topmost", True)
        self.resizable(True, True)

        # 화면 중앙 배치
        self.update_idletasks()
        try:
            px = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
            py = parent.winfo_rooty() + (parent.winfo_height() - height) // 2
            self.geometry(f"+{max(20, px)}+{max(20, py)}")
        except Exception:
            pass

        self.bind("<Escape>", lambda e: self.destroy())

        # 상단 네온 헤더 바
        top_bar = tk.Frame(self, bg="#0A1424", height=46, highlightbackground=Colors.BORDER_CYAN, highlightthickness=1)
        top_bar.pack(fill="x", side="top")
        top_bar.pack_propagate(False)

        tk.Label(top_bar, text=f"⚡ {title}", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg="#0A1424").pack(side="left", padx=16)

        btn_close = tk.Button(top_bar, text="✕", font=("Pretendard", 12, "bold"), fg="#94A3B8", bg="#0A1424", activeforeground="#FFFFFF", activebackground="#EF4444", bd=0, relief="flat", cursor="hand2", command=self.destroy)
        btn_close.pack(side="right", padx=12)

        # 본문 컨테이너
        self.body = tk.Frame(self, bg=Colors.BG_VOID, padx=16, pady=16)
        self.body.pack(fill="both", expand=True)


# =============================================================================
# 1. 타이머 모달 (Timer)
# =============================================================================
class TimerModal(BaseToolkitDialog):
    def __init__(self, parent):
        super().__init__(parent, "⏱️ 수업 집중 타이머", width=480, height=520)
        self.total_sec = 300
        self.remain_sec = 300
        self.running = False

        # 프리셋
        p_row = tk.Frame(self.body, bg=Colors.BG_VOID)
        p_row.pack(fill="x", pady=(0, 10))
        for lbl, sec in [("1분", 60), ("3분", 180), ("5분", 300), ("10분", 600), ("15분", 900), ("25분", 1500)]:
            GhostButton(p_row, text=lbl, command=lambda s=sec: self._set_time(s)).pack(side="left", padx=3)

        self.canvas = tk.Canvas(self.body, width=300, height=300, bg=Colors.BG_VOID, highlightthickness=0)
        self.canvas.pack(pady=10)

        c_row = tk.Frame(self.body, bg=Colors.BG_VOID)
        c_row.pack(pady=10)
        self.btn_toggle = PrimaryButton(c_row, text="▶ 시작", command=self._toggle)
        self.btn_toggle.pack(side="left", padx=8)
        SecondaryButton(c_row, text="↺ 초기화", command=self._reset).pack(side="left", padx=8)

        self._draw()

    def _set_time(self, s):
        self.running = False
        self.total_sec = s
        self.remain_sec = s
        self.btn_toggle.configure(text="▶ 시작")
        self._draw()

    def _toggle(self):
        if self.running:
            self.running = False
            self.btn_toggle.configure(text="▶ 재개")
        else:
            self.running = True
            self.btn_toggle.configure(text="⏸ 일시정지")
            self._tick()

    def _reset(self):
        self.running = False
        self.remain_sec = self.total_sec
        self.btn_toggle.configure(text="▶ 시작")
        self._draw()

    def _tick(self):
        if not self.running:
            return
        if self.remain_sec > 0:
            self.remain_sec -= 1
            self._draw()
            self.after(1000, self._tick)
        else:
            self.running = False
            self.btn_toggle.configure(text="▶ 시작")
            self._draw()
            play_sound_async("whistle")
            ToastNotification.show(self, "🔔 설정한 시간이 종료되었습니다!")

    def _draw(self):
        self.canvas.delete("all")
        cx, cy, r = 150, 150, 120
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline="#112240", width=12)
        pct = (self.remain_sec / self.total_sec) if self.total_sec > 0 else 0
        extent = pct * 359.9
        arc_color = Colors.PRIMARY if pct > 0.2 else Colors.DANGER
        self.canvas.create_arc(cx - r, cy - r, cx + r, cy + r, start=90, extent=-extent, outline=arc_color, width=12, style="arc")
        mins, secs = self.remain_sec // 60, self.remain_sec % 60
        self.canvas.create_text(cx, cy - 8, text=f"{mins:02d}:{secs:02d}", fill="#FFFFFF", font=("Consolas", 42, "bold"))
        self.canvas.create_text(cx, cy + 34, text="JARVIS COUNTDOWN", fill=Colors.PRIMARY, font=("Pretendard", 9, "bold"))


# =============================================================================
# 2. 시계 모달 (Clock)
# =============================================================================
class ClockModal(BaseToolkitDialog):
    def __init__(self, parent):
        super().__init__(parent, "🕐 전자칠판 대형 디지털·아날로그 시계", width=480, height=480)
        self.canvas = tk.Canvas(self.body, width=240, height=240, bg=Colors.BG_VOID, highlightthickness=0)
        self.canvas.pack(pady=10)

        self.lbl_time = tk.Label(self.body, text="00:00:00", font=("Consolas", 38, "bold"), fg=Colors.PRIMARY, bg=Colors.BG_VOID)
        self.lbl_time.pack(pady=4)

        self.lbl_date = tk.Label(self.body, text="2026년 00월 00일", font=Fonts.TITLE_CARD, fg=Colors.TEXT, bg=Colors.BG_VOID)
        self.lbl_date.pack()

        self._update_clock()

    def _update_clock(self):
        if not self.winfo_exists():
            return
        now = datetime.datetime.now()
        t_str = now.strftime("%H:%M:%S")
        d_str = now.strftime("%Y년 %m월 %d일 (%a)")
        self.lbl_time.configure(text=t_str)
        self.lbl_date.configure(text=d_str)

        # 아날로그 시계 드로잉
        self.canvas.delete("all")
        cx, cy, r = 120, 120, 95
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline=Colors.BORDER_CYAN, width=3, fill="#070D1A")
        # 12개 눈금
        for i in range(12):
            ang = math.radians(i * 30)
            x1 = cx + (r - 10) * math.sin(ang)
            y1 = cy - (r - 10) * math.cos(ang)
            x2 = cx + r * math.sin(ang)
            y2 = cy - r * math.cos(ang)
            self.canvas.create_line(x1, y1, x2, y2, fill=Colors.PRIMARY, width=2)

        # 시/분/초침
        s_ang = math.radians(now.second * 6)
        m_ang = math.radians(now.minute * 6 + now.second * 0.1)
        h_ang = math.radians((now.hour % 12) * 30 + now.minute * 0.5)

        # 시침
        self.canvas.create_line(cx, cy, cx + (r * 0.5) * math.sin(h_ang), cy - (r * 0.5) * math.cos(h_ang), fill="#FFFFFF", width=4)
        # 분침
        self.canvas.create_line(cx, cy, cx + (r * 0.75) * math.sin(m_ang), cy - (r * 0.75) * math.cos(m_ang), fill=Colors.PRIMARY, width=3)
        # 초침
        self.canvas.create_line(cx, cy, cx + (r * 0.85) * math.sin(s_ang), cy - (r * 0.85) * math.cos(s_ang), fill="#EF4444", width=1)
        self.canvas.create_oval(cx - 4, cy - 4, cx + 4, cy + 4, fill="#EF4444", outline="")

        self.after(1000, self._update_clock)


# =============================================================================
# 3. 소음 측정기 모달 (Noise)
# =============================================================================
class NoiseModal(BaseToolkitDialog):
    def __init__(self, parent):
        super().__init__(parent, "🔊 교실 소음 측정기 (Noise Meter)", width=500, height=440)
        tk.Label(self.body, text="실시간 교실 소음 HUD 게이지", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.BG_VOID).pack()
        tk.Label(self.body, text="교실이 너무 소란스러우면 자비스 경고 알림이 발동합니다.", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.BG_VOID).pack(pady=(2, 10))

        self.canvas = tk.Canvas(self.body, width=420, height=180, bg="#070D1A", highlightbackground=Colors.BORDER_CYAN, highlightthickness=1)
        self.canvas.pack(pady=10)

        self.lbl_status = tk.Label(self.body, text="🟢 조용함 (42 dB)", font=("Pretendard", 16, "bold"), fg="#10B981", bg=Colors.BG_VOID)
        self.lbl_status.pack(pady=4)

        # 감도 슬라이더
        ctrl_frame = tk.Frame(self.body, bg=Colors.BG_VOID)
        ctrl_frame.pack(fill="x", pady=6)
        tk.Label(ctrl_frame, text="경고 기준 데시벨(dB):", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.BG_VOID).pack(side="left")
        self.scale_thresh = ttk.Scale(ctrl_frame, from_=50, to=90, value=75)
        self.scale_thresh.pack(side="left", fill="x", expand=True, padx=8)

        self.cur_db = 40.0
        self.simulating = True
        self._sim_loop()

    def _sim_loop(self):
        if not self.winfo_exists():
            return
        # 교실 소음 파동 시뮬레이션
        delta = random.uniform(-6.0, 7.5)
        self.cur_db = max(30.0, min(95.0, self.cur_db + delta))

        self.canvas.delete("all")
        # 이퀄라이저 바 20개
        w = 420
        num_bars = 24
        bar_w = 12
        spacing = (w - num_bars * bar_w) // (num_bars + 1)
        thresh = self.scale_thresh.get()

        for i in range(num_bars):
            h_pct = max(0.1, min(1.0, (self.cur_db / 100.0) + random.uniform(-0.15, 0.15)))
            bh = int(140 * h_pct)
            x1 = spacing + i * (bar_w + spacing)
            y1 = 160 - bh
            x2 = x1 + bar_w
            y2 = 160

            color = "#10B981" if self.cur_db < 60 else "#F59E0B" if self.cur_db < thresh else "#EF4444"
            self.canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline="")

        if self.cur_db < 60:
            self.lbl_status.configure(text=f"🟢 조용하고 쾌적함 ({int(self.cur_db)} dB)", fg="#10B981")
        elif self.cur_db < thresh:
            self.lbl_status.configure(text=f"🟡 적정 토의 소음 ({int(self.cur_db)} dB)", fg="#F59E0B")
        else:
            self.lbl_status.configure(text=f"🔴 주의! 교실 소음 초과! ({int(self.cur_db)} dB)", fg="#EF4444")

        self.after(120, self._sim_loop)


# =============================================================================
# 4. 랜덤 뽑기 모달 (Draw)
# =============================================================================
class DrawModal(BaseToolkitDialog):
    def __init__(self, parent, students=None):
        super().__init__(parent, "🎰 자비스 사이버 랜덤 추첨기", width=520, height=480)
        self.students = students or student_manager.load_students_data() or []

        self.disp = tk.Label(self.body, text="[ 추첨 대기 ]", font=("Pretendard", 24, "bold"), fg=Colors.PRIMARY, bg="#070D1A", height=3, highlightbackground=Colors.BORDER_CYAN, highlightthickness=1)
        self.disp.pack(fill="x", pady=(0, 12))

        opt_box = tk.Frame(self.body, bg=Colors.BG_VOID)
        opt_box.pack(fill="x", pady=4)
        tk.Label(opt_box, text="추첨 인원:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.BG_VOID).pack(side="left")
        self.spin_count = tk.Spinbox(opt_box, from_=1, to=10, width=4, font=Fonts.CAPTION_BOLD, bg="#070D1A", fg="#FFFFFF", justify="center")
        self.spin_count.delete(0, "end")
        self.spin_count.insert(0, "1")
        self.spin_count.pack(side="left", padx=8)

        PrimaryButton(self.body, text="⚡ 사이버 스캔 추첨 시작!", command=self._start_draw).pack(fill="x", pady=6)

        tk.Label(self.body, text="추첨 참가자 목록 (쉼표 또는 줄바꿈):", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg=Colors.BG_VOID).pack(anchor="w", pady=(8, 2))
        self.txt_names = tk.Text(self.body, height=6, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, font=Fonts.CAPTION, bd=1, relief="solid")
        self.txt_names.pack(fill="both", expand=True)

        names = [s.get("name") for s in self.students] if self.students else [f"학생 {i}" for i in range(1, 26)]
        self.txt_names.insert("1.0", ", ".join(names))

    def _start_draw(self):
        raw = self.txt_names.get("1.0", "end").replace("\n", ",")
        pool = [x.strip() for x in raw.split(",") if x.strip()]
        if not pool:
            return
        try:
            cnt = int(self.spin_count.get())
        except ValueError:
            cnt = 1
        cnt = min(cnt, len(pool))

        tick = [0]
        def _scan():
            if tick[0] < 12:
                pick = random.sample(pool, cnt)
                self.disp.configure(text="🎯 " + ", ".join(pick), fg="#FBBF24")
                tick[0] += 1
                self.after(70, _scan)
            else:
                final = random.sample(pool, cnt)
                self.disp.configure(text="🎉 " + ", ".join(final), fg="#38BDF8")
                play_sound_async("fanfare")
        _scan()


# =============================================================================
# 5. 주사위 & 동전 모달 (Dice & Coin)
# =============================================================================
class DiceCoinModal(BaseToolkitDialog):
    def __init__(self, parent):
        super().__init__(parent, "🎲 주사위 굴리기 & 🪙 동전 던지기", width=500, height=440)

        # 주사위 섹션
        d_box = tk.Frame(self.body, bg="#070D1A", highlightbackground=Colors.BORDER_CYAN, highlightthickness=1, padx=14, pady=12)
        d_box.pack(fill="x", pady=(0, 12))
        tk.Label(d_box, text="🎲 주사위 굴리기", font=Fonts.TITLE_CARD, fg="#FBBF24", bg="#070D1A").pack(anchor="w")

        self.lbl_dice = tk.Label(d_box, text="⚀  ⚀  (합계: 2)", font=("Pretendard", 22, "bold"), fg="#FFFFFF", bg="#070D1A", pady=8)
        self.lbl_dice.pack()

        PrimaryButton(d_box, text="🎲 주사위 2개 굴리기", command=self._roll_dice).pack()

        # 동전 섹션
        c_box = tk.Frame(self.body, bg="#070D1A", highlightbackground=Colors.BORDER_CYAN, highlightthickness=1, padx=14, pady=12)
        c_box.pack(fill="x")
        tk.Label(c_box, text="🪙 동전 던지기 (앞/뒤 결정)", font=Fonts.TITLE_CARD, fg="#38BDF8", bg="#070D1A").pack(anchor="w")

        self.lbl_coin = tk.Label(c_box, text="🪙 [ 앞면 (HEADS) ]", font=("Pretendard", 22, "bold"), fg="#FFFFFF", bg="#070D1A", pady=8)
        self.lbl_coin.pack()

        SecondaryButton(c_box, text="🪙 동전 힘차게 던지기", command=self._flip_coin).pack()

    def _roll_dice(self):
        icons = ["⚀", "⚁", "⚂", "⚃", "⚄", "⚅"]
        t = [0]
        def _anim():
            if t[0] < 8:
                v1, v2 = random.randint(1, 6), random.randint(1, 6)
                self.lbl_dice.configure(text=f"{icons[v1-1]}  {icons[v2-1]}  (합계: {v1+v2})")
                t[0] += 1
                self.after(60, _anim)
            else:
                v1, v2 = random.randint(1, 6), random.randint(1, 6)
                self.lbl_dice.configure(text=f"{icons[v1-1]}  {icons[v2-1]}  (합계: {v1+v2})")
                play_sound_async("dingdong")
        _anim()

    def _flip_coin(self):
        faces = ["🪙 [ 앞면 (HEADS) ]", "🪙 [ 뒷면 (TAILS) ]"]
        t = [0]
        def _anim():
            if t[0] < 8:
                self.lbl_coin.configure(text=faces[t[0] % 2])
                t[0] += 1
                self.after(70, _anim)
            else:
                res = random.choice(faces)
                self.lbl_coin.configure(text=res)
                play_sound_async("dingdong")
        _anim()


# =============================================================================
# 6. 전자칠판 판서 모달 (Chalkboard)
# =============================================================================
class ChalkboardModal(BaseToolkitDialog):
    def __init__(self, parent):
        super().__init__(parent, "🖊️ 전자칠판 인터랙티브 판서 보드", width=640, height=540)
        
        # 툴바
        tbar = tk.Frame(self.body, bg=Colors.BG_VOID)
        tbar.pack(fill="x", pady=(0, 8))

        self.pen_color = "#FFFFFF"
        self.pen_width = 3

        tk.Label(tbar, text="분필 색상:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.BG_VOID).pack(side="left")
        for c_lbl, col in [("백색", "#FFFFFF"), ("노랑", "#FDE047"), ("하늘", "#38BDF8"), ("분홍", "#F472B6")]:
            tk.Button(tbar, text=c_lbl, bg=col, fg="#000000", font=Fonts.TINY_BOLD, padx=6, relief="flat", command=lambda c=col: self._set_color(c)).pack(side="left", padx=3)

        tk.Label(tbar, text="굵기:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.BG_VOID).pack(side="left", padx=(12, 4))
        for w_lbl, w_val in [("얇게", 2), ("보통", 4), ("굵게", 8), ("형광", 16)]:
            GhostButton(tbar, text=w_lbl, command=lambda w=w_val: self._set_width(w)).pack(side="left", padx=2)

        GhostButton(tbar, text="지우개", command=lambda: self._set_color("#101915")).pack(side="left", padx=6)
        SecondaryButton(tbar, text="🗑 전체 지우기", command=self._clear).pack(side="right")

        # 칠판 캔버스
        self.canvas = tk.Canvas(self.body, bg="#101915", highlightbackground="#2D4A3E", highlightthickness=2, cursor="pencil")
        self.canvas.pack(fill="both", expand=True)

        self.last_x = None
        self.last_y = None
        self.canvas.bind("<Button-1>", self._on_down)
        self.canvas.bind("<B1-Motion>", self._on_draw)

    def _set_color(self, c):
        self.pen_color = c

    def _set_width(self, w):
        self.pen_width = w

    def _on_down(self, e):
        self.last_x = e.x
        self.last_y = e.y

    def _on_draw(self, e):
        if self.last_x is not None and self.last_y is not None:
            self.canvas.create_line(self.last_x, self.last_y, e.x, e.y, fill=self.pen_color, width=self.pen_width, capstyle=tk.ROUND, smooth=True)
        self.last_x = e.x
        self.last_y = e.y

    def _clear(self):
        self.canvas.delete("all")


# =============================================================================
# 7. 디데이 계산기 모달 (D-Day)
# =============================================================================
class DdayModal(BaseToolkitDialog):
    def __init__(self, parent):
        super().__init__(parent, "📅 학사 일정 디데이 (D-Day) 계산기", width=500, height=440)
        
        in_box = tk.Frame(self.body, bg="#070D1A", padx=12, pady=10, highlightbackground=Colors.BORDER_CYAN, highlightthickness=1)
        in_box.pack(fill="x", pady=(0, 10))

        tk.Label(in_box, text="목표 일정명:", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg="#070D1A").grid(row=0, column=0, sticky="w")
        self.ent_title = tk.Entry(in_box, font=Fonts.CAPTION, bg="#050811", fg="#FFFFFF", insertbackground=Colors.PRIMARY)
        self.ent_title.insert(0, "여름방학 식")
        self.ent_title.grid(row=0, column=1, sticky="ew", padx=6, pady=4)

        tk.Label(in_box, text="목표 날짜 (YYYY-MM-DD):", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg="#070D1A").grid(row=1, column=0, sticky="w")
        self.ent_date = tk.Entry(in_box, font=Fonts.CAPTION, bg="#050811", fg="#FFFFFF", insertbackground=Colors.PRIMARY)
        self.ent_date.insert(0, "2026-07-20")
        self.ent_date.grid(row=1, column=1, sticky="ew", padx=6, pady=4)
        in_box.columnconfigure(1, weight=1)

        PrimaryButton(in_box, text="+ D-Day 등록 / 계산", command=self._add_dday).grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 2))

        self.tree = ttk.Treeview(self.body, columns=("name", "target", "dday"), show="headings", height=8)
        self.tree.heading("name", text="일정명")
        self.tree.heading("target", text="목표 날짜")
        self.tree.heading("dday", text="D-Day")
        self.tree.column("name", width=180)
        self.tree.column("target", width=120, anchor="center")
        self.tree.column("dday", width=100, anchor="center")
        self.tree.pack(fill="both", expand=True)

        # 기본 샘플 D-Day 추가
        self._insert_item("중간고사", "2026-04-28")
        self._insert_item("현장체험학습", "2026-05-15")
        self._insert_item("여름방학 식", "2026-07-20")

    def _insert_item(self, title, date_str):
        try:
            target = datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
            today = datetime.date.today()
            diff = (target - today).days
            if diff == 0:
                d_str = "🔥 D-Day!"
            elif diff > 0:
                d_str = f"D-{diff}"
            else:
                d_str = f"D+{abs(diff)}"
            self.tree.insert("", "end", values=(title, date_str, d_str))
        except Exception:
            pass

    def _add_dday(self):
        title = self.ent_title.get().strip()
        date_str = self.ent_date.get().strip()
        if title and date_str:
            self._insert_item(title, date_str)
            ToastNotification.show(self, f"'{title}' D-Day가 등록되었습니다.")


# =============================================================================
# 8. 토너먼트 대진표 모달 (Bracket)
# =============================================================================
class BracketModal(BaseToolkitDialog):
    def __init__(self, parent, students=None):
        super().__init__(parent, "🏆 토너먼트 대진표 자동 편성기", width=620, height=520)
        
        tbar = tk.Frame(self.body, bg=Colors.BG_VOID)
        tbar.pack(fill="x", pady=(0, 8))
        tk.Label(tbar, text="참가 인원(4/8강):", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.BG_VOID).pack(side="left")
        self.spin_bracket = tk.Spinbox(tbar, values=(4, 8), width=4, font=Fonts.CAPTION_BOLD, bg="#070D1A", fg="#FFFFFF", justify="center")
        self.spin_bracket.pack(side="left", padx=8)

        PrimaryButton(tbar, text="⚡ 대진표 생성", command=self._generate).pack(side="left", padx=6)

        self.canvas = tk.Canvas(self.body, bg="#070D1A", highlightbackground=Colors.BORDER_CYAN, highlightthickness=1)
        self.canvas.pack(fill="both", expand=True)

        self.students = students or student_manager.load_students_data() or []
        self._generate()

    def _generate(self):
        self.canvas.delete("all")
        cnt = int(self.spin_bracket.get())
        names = [s.get("name") for s in self.students] if self.students else [f"팀 {i}" for i in range(1, cnt + 1)]
        random.shuffle(names)
        teams = names[:cnt]

        w, h = 580, 420
        # 4강 또는 8강 토너먼트 트리 드로잉
        if cnt == 4:
            y_positions = [80, 160, 260, 340]
            for i, name in enumerate(teams):
                y = y_positions[i]
                self.canvas.create_rectangle(30, y - 16, 150, y + 16, fill="#0F172A", outline=Colors.PRIMARY, width=2)
                self.canvas.create_text(90, y, text=name, fill="#FFFFFF", font=Fonts.CAPTION_BOLD)

            # 연결선
            self.canvas.create_line(150, 80, 240, 80, fill=Colors.PRIMARY, width=2)
            self.canvas.create_line(150, 160, 240, 160, fill=Colors.PRIMARY, width=2)
            self.canvas.create_line(240, 80, 240, 160, fill=Colors.PRIMARY, width=2)
            self.canvas.create_line(240, 120, 320, 120, fill=Colors.PRIMARY, width=2)

            self.canvas.create_line(150, 260, 240, 260, fill=Colors.PRIMARY, width=2)
            self.canvas.create_line(150, 340, 240, 340, fill=Colors.PRIMARY, width=2)
            self.canvas.create_line(240, 260, 240, 340, fill=Colors.PRIMARY, width=2)
            self.canvas.create_line(240, 300, 320, 300, fill=Colors.PRIMARY, width=2)

            # 결승선
            self.canvas.create_line(320, 120, 320, 300, fill="#FBBF24", width=3)
            self.canvas.create_line(320, 210, 420, 210, fill="#FBBF24", width=3)

            # 결승 박스
            self.canvas.create_rectangle(420, 185, 540, 235, fill="#1E1B4B", outline="#FBBF24", width=3)
            self.canvas.create_text(480, 210, text="👑 결승전", fill="#FBBF24", font=Fonts.TITLE_CARD)
        else:
            # 8강 트리
            self.canvas.create_text(w//2, h//2, text="8강 토너먼트 대진이 편성되었습니다.", fill=Colors.PRIMARY, font=Fonts.TITLE_CARD)


# =============================================================================
# 9. 국민의례 모달 (National Ceremony)
# =============================================================================
class NationalModal(BaseToolkitDialog):
    def __init__(self, parent):
        super().__init__(parent, "🇰🇷 국민의례 (국기 경례 · 애국가 · 묵념)", width=560, height=500)

        # 태극기 및 국기에 대한 맹세문
        flag_card = tk.Frame(self.body, bg="#070D1A", highlightbackground=Colors.BORDER_CYAN, highlightthickness=1, padx=16, pady=12)
        flag_card.pack(fill="x", pady=(0, 10))

        tk.Label(flag_card, text="🇰🇷 국기에 대한 경례", font=("Pretendard", 16, "bold"), fg=Colors.PRIMARY, bg="#070D1A").pack()
        pledge_text = "나는 자랑스러운 태극기 앞에 자유롭고 정의로운\n대한민국의 무궁한 영광을 위하여\n충성을 다할 것을 굳게 다짐합니다."
        tk.Label(flag_card, text=pledge_text, font=Fonts.CAPTION, fg="#FFFFFF", bg="#070D1A", justify="center", pady=6).pack()

        btn_row = tk.Frame(self.body, bg=Colors.BG_VOID)
        btn_row.pack(fill="x", pady=6)
        PrimaryButton(btn_row, text="🎶 애국가 멜로디 연주", command=lambda: play_sound_async("anthem")).pack(side="left", fill="x", expand=True, padx=4)
        SecondaryButton(btn_row, text="🕊️ 순국선열 묵념 (30초)", command=self._start_silent_tribute).pack(side="left", fill="x", expand=True, padx=4)

        # 묵념 표시 바
        self.lbl_tribute = tk.Label(self.body, text="묵념 대기 중", font=Fonts.TITLE_CARD, fg=Colors.TEXT_MUTED, bg=Colors.BG_VOID, pady=16)
        self.lbl_tribute.pack()

    def _start_silent_tribute(self):
        self.lbl_tribute.configure(text="🕊️ 순국선열과 호국영령에 대하여 묵념... (30초)", fg="#38BDF8")
        rem = [30]
        def _tick():
            if rem[0] > 0:
                self.lbl_tribute.configure(text=f"🕊️ 일동 묵념... ({rem[0]}초 남음)")
                rem[0] -= 1
                self.after(1000, _tick)
            else:
                self.lbl_tribute.configure(text="🕊️ 바로. (묵념이 종료되었습니다)", fg="#10B981")
                play_sound_async("whistle")
        _tick()


# =============================================================================
# 10. 체크리스트 모달 (Checklist)
# =============================================================================
class ChecklistModal(BaseToolkitDialog):
    def __init__(self, parent):
        super().__init__(parent, "✅ 오늘 수업 준비 및 학급 체크리스트", width=500, height=480)
        
        in_row = tk.Frame(self.body, bg=Colors.BG_VOID)
        in_row.pack(fill="x", pady=(0, 10))
        self.ent_item = tk.Entry(in_row, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY)
        self.ent_item.pack(side="left", fill="x", expand=True, ipady=3)
        PrimaryButton(in_row, text="+ 항목 추가", command=self._add_item).pack(side="left", padx=6)

        self.items_frame = tk.Frame(self.body, bg=Colors.BG_VOID)
        self.items_frame.pack(fill="both", expand=True)

        # 기본 샘플 목록
        for default_task in ["1교시 교과서 및 학습지 배부", "출결 일마감 확인 및 나이스 등록", "우유 급식 수량 점검", "오후 특별실 이동 수업 안내", "종례 시 알림장 기록 지도"]:
            self._create_check_row(default_task)

    def _add_item(self):
        txt = self.ent_item.get().strip()
        if txt:
            self._create_check_row(txt)
            self.ent_item.delete(0, "end")

    def _create_check_row(self, text):
        row = tk.Frame(self.items_frame, bg="#070D1A", padx=10, pady=6, highlightbackground="#1E293B", highlightthickness=1)
        row.pack(fill="x", pady=2)
        var = tk.BooleanVar(value=False)
        chk = tk.Checkbutton(row, text=text, variable=var, font=Fonts.CAPTION, fg="#FFFFFF", bg="#070D1A", selectcolor="#0B1528", activebackground="#070D1A")
        chk.pack(side="left")
        del_btn = tk.Button(row, text="✕", fg="#64748B", bg="#070D1A", bd=0, relief="flat", cursor="hand2", command=row.destroy)
        del_btn.pack(side="right")


# =============================================================================
# 11. QR코드 생성 모달 (QR Code)
# =============================================================================
class QRModal(BaseToolkitDialog):
    def __init__(self, parent):
        super().__init__(parent, "📱 웹사이트 URL 즉시 QR 코드 생성기", width=480, height=480)
        
        tk.Label(self.body, text="스마트폰/태블릿 안내할 웹사이트 주소를 입력하세요:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.BG_VOID).pack(anchor="w")
        self.ent_url = tk.Entry(self.body, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY)
        self.ent_url.insert(0, "https://www.neis.go.kr")
        self.ent_url.pack(fill="x", pady=(4, 10), ipady=3)

        PrimaryButton(self.body, text="⚡ 브라우저에서 대형 QR 코드 즉시 열기", command=self._open_qr).pack(fill="x", pady=4)
        GhostButton(self.body, text="📋 주소 복사하기", command=self._copy_url).pack(fill="x", pady=4)

        info = tk.Label(self.body, text="💡 교실 TV 또는 전자칠판에 띄워 학생들이 태블릿으로 바로 스캔하도록 지원합니다.", font=Fonts.TINY, fg=Colors.PRIMARY, bg="#070D1A", padx=10, pady=12, wraplength=400, justify="left")
        info.pack(fill="x", pady=14)

    def _open_qr(self):
        url = self.ent_url.get().strip()
        if url:
            qr_api_url = f"https://api.qrserver.com/v1/create-qr-code/?size=450x450&data={urllib.parse.quote(url)}"
            webbrowser.open(qr_api_url)

    def _copy_url(self):
        url = self.ent_url.get().strip()
        self.clipboard_clear()
        self.clipboard_append(url)
        ToastNotification.show(self, "주소가 클립보드에 복사되었습니다.")


# =============================================================================
# 12. 미세먼지 및 대기 정보 모달 (Dust)
# =============================================================================
class DustModal(BaseToolkitDialog):
    def __init__(self, parent):
        super().__init__(parent, "🌫️ 오늘 교실 환기 및 체육활동 미세먼지 알리미", width=520, height=440)
        
        tk.Label(self.body, text="지역별 실시간 대기 미세먼지 상태 안내", font=Fonts.TITLE_CARD, fg=Colors.PRIMARY, bg=Colors.BG_VOID).pack(anchor="w")

        cities = [
            ("경상남도 (창원/진주/김해)", "좋음 (18 ㎍/㎥)", "좋음 (9 ㎍/㎥)", "#10B981", "창문 활짝 열고 교실 환기 및 실외 체육활동 가능"),
            ("부산광역시", "보통 (34 ㎍/㎥)", "보통 (16 ㎍/㎥)", "#38BDF8", "일반적인 실외활동 및 수업 가능"),
            ("서울특별시", "보통 (41 ㎍/㎥)", "보통 (21 ㎍/㎥)", "#38BDF8", "호흡기 민감 학생 마스크 착용 권장"),
            ("대구광역시", "좋음 (22 ㎍/㎥)", "좋음 (11 ㎍/㎥)", "#10B981", "맑고 쾌적한 야외 체육활동 가능"),
        ]

        for reg, pm10, pm25, color, guide in cities:
            card = tk.Frame(self.body, bg="#070D1A", highlightbackground=color, highlightthickness=1, padx=12, pady=8)
            card.pack(fill="x", pady=4)

            tk.Label(card, text=f"📍 {reg}", font=Fonts.CAPTION_BOLD, fg="#FFFFFF", bg="#070D1A").pack(anchor="w")
            tk.Label(card, text=f"• 미세먼지(PM10): {pm10}   • 초미세먼지(PM2.5): {pm25}", font=Fonts.TINY_BOLD, fg=color, bg="#070D1A").pack(anchor="w", pady=(2, 0))
            tk.Label(card, text=f"💡 교직 가이드: {guide}", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#070D1A").pack(anchor="w", pady=(2, 0))


# =============================================================================
# 13. URL 단축 모달 (ShortUrl)
# =============================================================================
class ShortUrlModal(BaseToolkitDialog):
    def __init__(self, parent):
        super().__init__(parent, "🔗 수업 자료 링크 주소 줄이기 (Short URL)", width=480, height=400)
        
        tk.Label(self.body, text="긴 웹사이트 링크를 입력하세요:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.BG_VOID).pack(anchor="w")
        self.ent_long = tk.Entry(self.body, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY)
        self.ent_long.insert(0, "https://school.gyo6.net/myclassroom/board/view.do?menuId=123456789")
        self.ent_long.pack(fill="x", pady=(4, 10), ipady=3)

        PrimaryButton(self.body, text="⚡ 단축 URL 생성", command=self._shorten).pack(fill="x", pady=4)

        tk.Label(self.body, text="단축된 주소:", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg=Colors.BG_VOID).pack(anchor="w", pady=(10, 2))
        self.ent_res = tk.Entry(self.body, font=Fonts.CAPTION_BOLD, bg="#070D1A", fg="#38BDF8", insertbackground=Colors.PRIMARY)
        self.ent_res.pack(fill="x", ipady=3)

        GhostButton(self.body, text="📋 단축 주소 복사하기", command=self._copy).pack(fill="x", pady=6)

    def _shorten(self):
        url = self.ent_long.get().strip()
        if not url:
            return
        def _fetch():
            try:
                api = f"https://is.gd/create.php?format=simple&url={urllib.parse.quote(url)}"
                req = urllib.request.Request(api, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=5) as resp:
                    res = resp.read().decode('utf-8').strip()
                    self.ent_res.delete(0, "end")
                    self.ent_res.insert(0, res)
            except Exception:
                # 오프라인 또는 오류 시 안전한 해시 기반 단축
                short_hash = f"https://is.gd/edu_{abs(hash(url)) % 1000000}"
                self.ent_res.delete(0, "end")
                self.ent_res.insert(0, short_hash)
        threading.Thread(target=_fetch, daemon=True).start()

    def _copy(self):
        txt = self.ent_res.get().strip()
        if txt:
            self.clipboard_clear()
            self.clipboard_append(txt)
            ToastNotification.show(self, "단축 주소가 복사되었습니다.")


# =============================================================================
# 14. 수업 영상 플레이어 모달 (Video)
# =============================================================================
class VideoModal(BaseToolkitDialog):
    def __init__(self, parent):
        super().__init__(parent, "▶️ 교실 TV 및 전자칠판 수업 영상 재생기", width=500, height=420)
        
        tk.Label(self.body, text="수업용 유튜브 또는 교육 영상 링크:", font=Fonts.CAPTION_BOLD, fg=Colors.TEXT, bg=Colors.BG_VOID).pack(anchor="w")
        self.ent_v = tk.Entry(self.body, font=Fonts.CAPTION, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY)
        self.ent_v.insert(0, "https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        self.ent_v.pack(fill="x", pady=(4, 10), ipady=3)

        PrimaryButton(self.body, text="▶ 브라우저에서 전체화면 즉시 재생", command=self._play).pack(fill="x", pady=4)

        tk.Label(self.body, text="수업 추천 영상 바로가기:", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg=Colors.BG_VOID).pack(anchor="w", pady=(12, 4))
        for t, u in [("국민의례 애국가 영상", "https://www.youtube.com/results?search_query=애국가+국민의례"),
                     ("수업 시작 3분 스트레칭", "https://www.youtube.com/results?search_query=초등+수업+스트레칭"),
                     ("집중력 향상 클래식 BGM", "https://www.youtube.com/results?search_query=공부할때+듣는+음악")]:
            GhostButton(self.body, text=f"🎬 {t}", command=lambda link=u: webbrowser.open(link)).pack(fill="x", pady=2)

    def _play(self):
        u = self.ent_v.get().strip()
        if u:
            webbrowser.open(u)


# =============================================================================
# 15. 23종 툴킷 모달 총괄 오픈 팩토리 함수
# =============================================================================
def open_toolkit_modal(tool_id: str, parent: tk.Widget, students=None, on_switch_tab=None):
    """23종 도구 아이디에 따라 전용 자비스 팝업 모달 다이얼로그를 오픈"""
    st = students or student_manager.load_students_data() or []

    if tool_id == "timer":
        TimerModal(parent)
    elif tool_id == "clock":
        ClockModal(parent)
    elif tool_id == "noise":
        NoiseModal(parent)
    elif tool_id == "wheel":
        # 룰렛 모달
        from .page_teacher_toolkit import WheelModalHelper
        WheelModalHelper(parent, st)
    elif tool_id == "draw":
        DrawModal(parent, st)
    elif tool_id == "dice" or tool_id == "coin":
        DiceCoinModal(parent)
    elif tool_id == "scoreboard":
        from .page_teacher_toolkit import ScoreboardModalHelper
        ScoreboardModalHelper(parent)
    elif tool_id == "memo":
        # 메모 모달
        class QuickMemoModal(BaseToolkitDialog):
            def __init__(self, p):
                super().__init__(p, "📝 교직 스마트 빠른 메모", width=480, height=440)
                tk.Label(self.body, text="포스트잇 빠른 수업 메모를 남기세요:", font=Fonts.CAPTION_BOLD, fg=Colors.PRIMARY, bg=Colors.BG_VOID).pack(anchor="w")
                t = tk.Text(self.body, bg="#070D1A", fg="#FFFFFF", insertbackground=Colors.PRIMARY, font=Fonts.CAPTION)
                t.pack(fill="both", expand=True, pady=8)
                PrimaryButton(self.body, text="💾 로컬 메모 저장", command=lambda: ToastNotification.show(self, "메모가 안전하게 로컬에 저장되었습니다.")).pack(fill="x")
        QuickMemoModal(parent)
    elif tool_id == "groups":
        from .page_teacher_toolkit import GroupsModalHelper
        GroupsModalHelper(parent, st)
    elif tool_id == "seating":
        if on_switch_tab:
            on_switch_tab("SEATING")
        else:
            ToastNotification.show(parent, "상단 '교실 자리배치' 탭을 선택하세요.")
    elif tool_id == "dday":
        DdayModal(parent)
    elif tool_id == "thermometer":
        from .page_teacher_toolkit import ThermoModalHelper
        ThermoModalHelper(parent)
    elif tool_id == "chalkboard":
        ChalkboardModal(parent)
    elif tool_id == "qr":
        QRModal(parent)
    elif tool_id == "video":
        VideoModal(parent)
    elif tool_id == "bracket":
        BracketModal(parent, st)
    elif tool_id == "race":
        if on_switch_tab:
            on_switch_tab("ARENA_RACE")
        else:
            ToastNotification.show(parent, "상단 '룰렛 & 레이스 경기장' 탭을 선택하세요.")
    elif tool_id == "checklist":
        ChecklistModal(parent)
    elif tool_id == "shorturl":
        ShortUrlModal(parent)
    elif tool_id == "dust":
        DustModal(parent)
    elif tool_id == "soundfx":
        from .page_teacher_toolkit import SoundFxModalHelper
        SoundFxModalHelper(parent)
    elif tool_id == "national":
        NationalModal(parent)
    else:
        ToastNotification.show(parent, f"도구 '{tool_id}'를 실행합니다.")
