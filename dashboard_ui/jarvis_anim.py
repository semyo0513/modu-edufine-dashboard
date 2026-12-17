# -*- coding: utf-8 -*-
"""모두의 대시보드 - 자비스(JARVIS) 아크 리액터 애니메이션 HUD (jarvis_anim.py)
경량 최적화: CPU 점유율 0% 유지, 정밀 벡터 그래픽 캐싱 및 초경량 펄스 렌더러
"""

import math
import tkinter as tk
from typing import Optional


class JarvisArcReactorCanvas(tk.Canvas):
    """Tkinter Canvas 기반 초경량 고성능 자비스 아크 리액터 HUD"""

    def __init__(self, parent, size: int = 74, bg: str = "#070D1A", **kwargs):
        super().__init__(
            parent,
            width=size,
            height=size,
            bg=bg,
            highlightthickness=0,
            bd=0,
            **kwargs,
        )
        self.size = size
        self.cx = size / 2.0
        self.cy = size / 2.0
        self.radius = (size / 2.0) - 5

        self.angle_outer = 0.0
        self.pulse = 0.5
        self._running = True

        self.bind("<Destroy>", self._on_destroy)
        self._render_static()
        # 1초에 한 번만 가볍게 펄스 업데이트하여 CPU 점유율 완전 제로화
        self._schedule_light_pulse()

    def _on_destroy(self, event=None):
        self._running = False

    def _render_static(self):
        try:
            if not self.winfo_exists():
                return
            self.delete("all")

            # 1. 외곽 고정 눈금 링
            r_out = self.radius
            num_ticks = 12
            for i in range(num_ticks):
                deg = i * (360 / num_ticks)
                rad = math.radians(deg)
                x1 = self.cx + (r_out - 3) * math.cos(rad)
                y1 = self.cy + (r_out - 3) * math.sin(rad)
                x2 = self.cx + r_out * math.cos(rad)
                y2 = self.cy + r_out * math.sin(rad)
                tick_color = "#00F0FF" if i % 3 == 0 else "#0C3255"
                self.create_line(x1, y1, x2, y2, fill=tick_color, width=1.5)

            # 2. 중간 3단 아크 링
            r_mid = self.radius * 0.78
            for arc_start in [15, 135, 255]:
                self.create_arc(
                    self.cx - r_mid,
                    self.cy - r_mid,
                    self.cx + r_mid,
                    self.cy + r_mid,
                    start=arc_start,
                    extent=80,
                    style="arc",
                    outline="#38BDF8",
                    width=2,
                )

            # 3. 코어 발광 링
            r_core = self.radius * 0.44
            self.create_oval(
                self.cx - r_core - 3,
                self.cy - r_core - 3,
                self.cx + r_core + 3,
                self.cy + r_core + 3,
                outline="#00385C",
                width=2,
            )
            self.create_oval(
                self.cx - r_core,
                self.cy - r_core,
                self.cx + r_core,
                self.cy + r_core,
                fill="#052E44",
                outline="#00F0FF",
                width=1.5,
            )

            # 4. 중심 삼각 레티클
            r_inner = r_core * 0.65
            tri_pts = []
            for k in range(3):
                t_deg = (k * 120) - 30
                t_rad = math.radians(t_deg)
                tri_pts.append(self.cx + r_inner * math.cos(t_rad))
                tri_pts.append(self.cy + r_inner * math.sin(t_rad))
            self.create_polygon(tri_pts, fill="", outline="#00F0FF", width=1.5)

            # 중심 네온 도트
            self.create_oval(self.cx - 2.5, self.cy - 2.5, self.cx + 2.5, self.cy + 2.5, fill="#FFFFFF", outline="#00F0FF")

            # 5. JARVIS 텍스트
            self.create_text(
                self.cx,
                self.cy + self.radius - 1,
                text="J.A.R.V.I.S",
                font=("Consolas", 6, "bold"),
                fill="#38BDF8",
            )
        except Exception:
            pass

    def _schedule_light_pulse(self):
        if not self._running:
            return
        try:
            if not self.winfo_exists():
                self._running = False
                return
            # 1초마다 살짝 깜빡임 없이 안정 유지
            self.after(2000, self._schedule_light_pulse)
        except Exception:
            self._running = False

