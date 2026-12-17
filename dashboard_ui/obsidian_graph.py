# -*- coding: utf-8 -*-
"""모두의 대시보드 - 옵시디언 지식 네트워크 그래프 뷰 (obsidian_graph.py)
로컬 메모 및 교직 노트를 시각화하는 옵시디언(Obsidian) 인터랙티브 지식 그래프
"""

import math
import random
import re
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable, Dict, List, Optional, Tuple

from dashboard_core import (
    memo_manager,
    student_manager,
    counseling_manager,
    config_manager,
)
from dashboard_core.timetable_system import get_timetable_system
from .design_tokens import Colors, Fonts


class ObsidianGraphCanvas(tk.Frame):
    """옵시디언 스타일 지식 네트워크 그래프 뷰 위젯"""

    def __init__(self, parent, on_node_selected: Optional[Callable[[Dict[str, Any]], None]] = None, **kwargs):
        super().__init__(parent, bg="#060A14", **kwargs)
        self.on_node_selected = on_node_selected

        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.edges: List[Tuple[str, str, float]] = []

        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0

        self.drag_node_id = None
        self.pan_start_x = 0
        self.pan_start_y = 0
        self.is_panning = False

        self._simulation_step = 0
        self._sim_running = True

        self._build_ui()
        self.load_graph_data()
        self._run_physics_tick()

    def _build_ui(self):
        # 상단 툴바
        toolbar = tk.Frame(self, bg="#0B1324", padx=12, pady=6)
        toolbar.pack(fill="x")

        tk.Label(toolbar, text="🔮 옵시디언 지식 그래프 뷰", font=("Pretendard", 11, "bold"), fg=Colors.PRIMARY, bg="#0B1324").pack(side="left")
        self.lbl_node_count = tk.Label(toolbar, text="노드 0개 | 연결 0개", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#0B1324")
        self.lbl_node_count.pack(side="left", padx=10)

        # 줌 및 재정렬 버튼
        btn_box = tk.Frame(toolbar, bg="#0B1324")
        btn_box.pack(side="right")

        tk.Button(
            btn_box, text="새 메모 작성", font=Fonts.TINY, bg=Colors.PRIMARY, fg="#050811",
            relief="flat", bd=0, padx=8, pady=3, cursor="hand2", command=self._add_quick_note
        ).pack(side="left", padx=3)

        tk.Button(
            btn_box, text="⚡ 그래프 재정렬", font=Fonts.TINY, bg="#1E293B", fg="#E2E8F0",
            relief="flat", bd=0, padx=8, pady=3, cursor="hand2", command=self.reset_layout
        ).pack(side="left", padx=3)

        tk.Button(
            btn_box, text="＋", font=("Consolas", 11, "bold"), bg="#1E293B", fg="#E2E8F0",
            relief="flat", bd=0, padx=6, pady=2, cursor="hand2", command=lambda: self._zoom(1.15)
        ).pack(side="left", padx=2)

        tk.Button(
            btn_box, text="－", font=("Consolas", 11, "bold"), bg="#1E293B", fg="#E2E8F0",
            relief="flat", bd=0, padx=6, pady=2, cursor="hand2", command=lambda: self._zoom(0.85)
        ).pack(side="left", padx=2)

        # 메인 캔버스
        self.canvas = tk.Canvas(self, bg="#060A14", highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)

        self.canvas.bind("<ButtonPress-1>", self._on_mouse_down)
        self.canvas.bind("<B1-Motion>", self._on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_mouse_up)

        self.canvas.bind("<ButtonPress-2>", self._start_pan)
        self.canvas.bind("<B2-Motion>", self._pan_move)
        self.canvas.bind("<ButtonPress-3>", self._start_pan)
        self.canvas.bind("<B3-Motion>", self._pan_move)

        self.canvas.bind("<MouseWheel>", self._on_wheel)

    def load_graph_data(self):
        """스마트메모, 포스트잇, 학생 생기부 누가기록, 진도 등 대시보드 전체 데이터를 통합한 옵시디언 지식 네트워크 구축"""
        self.nodes.clear()
        self.edges.clear()

        # 주요 허브 카테고리 태그 노드들
        hub_tags = {
            "#스마트메모": ("#38BDF8", 15),
            "#포스트잇": ("#FBBF24", 15),
            "#학생생기부": ("#34D399", 15),
            "#상담일지": ("#F43F5E", 14),
            "#수업진도": ("#A78BFA", 15),
            "#교직행정": ("#818CF8", 14),
        }

        for tag, (col, sz) in hub_tags.items():
            t_id = f"hub_{tag}"
            self.nodes[t_id] = {
                "id": t_id,
                "type": "tag",
                "label": tag,
                "full_title": f"허브 카테고리: {tag}",
                "content": f"대시보드 핵심 영역: {tag}",
                "tags": [tag],
                "color": col,
                "size": sz,
                "x": random.uniform(-220, 220),
                "y": random.uniform(-160, 160),
                "vx": 0.0,
                "vy": 0.0,
            }

        # -------------------------------------------------------------
        # 1. 스마트 메모 (로컬 마크다운 노트)
        # -------------------------------------------------------------
        memos = memo_manager.get_all_memos()
        for m in memos:
            m_id = f"memo_{m['id']}"
            content = m.get("content", "")
            title = m.get("title", "무제 메모")
            found_tags = re.findall(r"#[가-힣a-zA-Z0-9_]+", content) or ["#스마트메모"]

            self.nodes[m_id] = {
                "id": m_id,
                "type": "note",
                "label": title[:10] + (".." if len(title) > 10 else ""),
                "full_title": f"📝 {title}",
                "content": content,
                "tags": found_tags,
                "color": "#38BDF8",
                "size": 9,
                "x": random.uniform(-200, 200),
                "y": random.uniform(-160, 160),
                "vx": 0.0,
                "vy": 0.0,
            }
            # 허브 및 태그 연결
            self.edges.append((m_id, "hub_#스마트메모", 1.0))
            for tg in found_tags:
                t_hub_id = f"hub_{tg}"
                if t_hub_id not in self.nodes:
                    self.nodes[t_hub_id] = {
                        "id": t_hub_id,
                        "type": "tag",
                        "label": tg,
                        "full_title": f"태그: {tg}",
                        "content": f"태그 지식 허브: {tg}",
                        "tags": [tg],
                        "color": "#38BDF8",
                        "size": 13,
                        "x": random.uniform(-220, 220),
                        "y": random.uniform(-160, 160),
                        "vx": 0.0,
                        "vy": 0.0,
                    }
                self.edges.append((m_id, t_hub_id, 1.0))

        # -------------------------------------------------------------
        # 2. 포스트잇 퀵 메모 및 할 일(Todo)
        # -------------------------------------------------------------
        m_data = memo_manager.load_memo_data()
        quick_txt = m_data.get("quick_memo", "").strip()
        if quick_txt:
            q_id = "postit_quick"
            self.nodes[q_id] = {
                "id": q_id,
                "type": "postit",
                "label": "📌 바탕 포스트잇",
                "full_title": "📌 대시보드 바탕 포스트잇 퀵 메모",
                "content": quick_txt,
                "tags": ["#포스트잇"],
                "color": "#FBBF24",
                "size": 11,
                "x": random.uniform(-120, 120),
                "y": random.uniform(-100, 100),
                "vx": 0.0,
                "vy": 0.0,
            }
            self.edges.append((q_id, "hub_#포스트잇", 1.2))

        for idx, todo in enumerate(m_data.get("todos", [])[:10]):
            t_txt = todo.get("text", "")
            done = todo.get("done", False)
            if not t_txt:
                continue
            td_id = f"todo_{idx}"
            self.nodes[td_id] = {
                "id": td_id,
                "type": "todo",
                "label": ("✓ " if done else "□ ") + (t_txt[:8] + ".."),
                "full_title": f"할 일: {t_txt} ({'완료' if done else '진행중'})",
                "content": f"할 일 항목: {t_txt}\n상태: {'완료' if done else '미완료'}",
                "tags": ["#포스트잇", "#교직행정"],
                "color": "#94A3B8" if done else "#F59E0B",
                "size": 7,
                "x": random.uniform(-160, 160),
                "y": random.uniform(-120, 120),
                "vx": 0.0,
                "vy": 0.0,
            }
            self.edges.append((td_id, "hub_#포스트잇", 0.9))

        # -------------------------------------------------------------
        # 3. 학생 생기부 누가기록 및 상담 일지
        # -------------------------------------------------------------
        students = student_manager.load_students_data() or []
        for s in students[:25]:  # 상위/전체 학생 노드
            s_num = s.get("num", "")
            s_name = s.get("name", "학생")
            s_id = f"stu_{s_num}_{s_name}"
            s_role = s.get("role", "")
            s_memo = s.get("memos", "").strip()

            self.nodes[s_id] = {
                "id": s_id,
                "type": "student",
                "label": f"👤{s_num}.{s_name}",
                "full_title": f"학생: {s_num}번 {s_name} ({s_role})",
                "content": f"관찰 특기 키워드: {s_memo or '없음'}\n역할: {s_role}",
                "tags": ["#학생생기부"],
                "color": "#34D399",
                "size": 10,
                "x": random.uniform(-250, 250),
                "y": random.uniform(-200, 200),
                "vx": 0.0,
                "vy": 0.0,
            }
            self.edges.append((s_id, "hub_#학생생기부", 1.0))

            # 생기부 작성 문안이 있는 경우 별도 노드 연결
            gen_recs = s.get("generated_records", {})
            for cat, rec_obj in gen_recs.items():
                rec_txt = rec_obj.get("text", "") if isinstance(rec_obj, dict) else str(rec_obj)
                if rec_txt.strip():
                    r_id = f"rec_{s_num}_{cat}"
                    self.nodes[r_id] = {
                        "id": r_id,
                        "type": "record",
                        "label": f"📄{s_name}-{cat[:4]}",
                        "full_title": f"[{s_name}] {cat} 생기부 기록",
                        "content": rec_txt,
                        "tags": ["#학생생기부"],
                        "color": "#10B981",
                        "size": 7,
                        "x": random.uniform(-220, 220),
                        "y": random.uniform(-180, 180),
                        "vx": 0.0,
                        "vy": 0.0,
                    }
                    self.edges.append((r_id, s_id, 1.2))

        # 상담 일지 노드 연결
        counsel_logs = counseling_manager.load_counseling_logs()
        for idx, log in enumerate(counsel_logs[:15]):
            c_num = log.get("student_num", "")
            c_sum = log.get("summary", "")
            c_id = f"counsel_{idx}"
            self.nodes[c_id] = {
                "id": c_id,
                "type": "counseling",
                "label": f"🩺상담:{c_sum[:7]}..",
                "full_title": f"[{c_num}번 학생 상담] {log.get('date', '')} {c_sum}",
                "content": f"내용: {c_sum}\n조치/소견: {log.get('action', '')}",
                "tags": ["#상담일지", "#학생생기부"],
                "color": "#F43F5E",
                "size": 8,
                "x": random.uniform(-180, 180),
                "y": random.uniform(-160, 160),
                "vx": 0.0,
                "vy": 0.0,
            }
            self.edges.append((c_id, "hub_#상담일지", 1.1))
            # 해당 학생이 그래프에 있으면 연결
            matching_stu = next((nid for nid in self.nodes if nid.startswith(f"stu_{c_num}_")), None)
            if matching_stu:
                self.edges.append((c_id, matching_stu, 1.3))

        # -------------------------------------------------------------
        # 4. 수업 진도 및 시간표 교과 연결
        # -------------------------------------------------------------
        cfg = config_manager.load_config()
        my_sub = cfg.get("subject", "담당교과")
        my_grade = cfg.get("grade", "1")
        my_class = cfg.get("class_num", "1")

        curric_id = "curric_main"
        self.nodes[curric_id] = {
            "id": curric_id,
            "type": "curriculum",
            "label": f"📚{my_grade}학년 {my_sub}",
            "full_title": f"📚 {my_grade}학년 {my_class}반 {my_sub} 수업 및 학기 진도",
            "content": f"과목: {my_sub}\n담당: {my_grade}학년 {my_class}반\n진도: 1학기 교육과정 정상 편성",
            "tags": ["#수업진도"],
            "color": "#A78BFA",
            "size": 13,
            "x": random.uniform(-140, 140),
            "y": random.uniform(-120, 120),
            "vx": 0.0,
            "vy": 0.0,
        }
        self.edges.append((curric_id, "hub_#수업진도", 1.2))

        # 시간표에서 담당 학급들 추출하여 진도 노드 연결
        try:
            ts = get_timetable_system()
            all_teachers = ts.get_all_teacher_names()
            if all_teachers:
                weekly = ts.get_teacher_weekly(all_teachers[0])
                handled_classes = set()
                for d, lessons in weekly.items():
                    for l in lessons:
                        cls_n = l.get("class", "")
                        sub_n = l.get("subject", "")
                        if cls_n and sub_n and sub_n != "공강" and cls_n not in handled_classes:
                            handled_classes.add(cls_n)
                            cls_id = f"cls_{cls_n}"
                            self.nodes[cls_id] = {
                                "id": cls_id,
                                "type": "class_progress",
                                "label": f"🏫{cls_n} {sub_n}",
                                "full_title": f"{cls_n} {sub_n} 진도 관리",
                                "content": f"{cls_n} {sub_n} 수업 시수 및 주간 진도 체크",
                                "tags": ["#수업진도"],
                                "color": "#818CF8",
                                "size": 9,
                                "x": random.uniform(-180, 180),
                                "y": random.uniform(-150, 150),
                                "vx": 0.0,
                                "vy": 0.0,
                            }
                            self.edges.append((cls_id, curric_id, 1.1))
        except Exception:
            pass

        self.lbl_node_count.configure(
            text=f"총 {len(self.nodes)}개 지식 노드 | {len(self.edges)}개 연결선 (메모·포스트잇·생기부·진도 통합)"
        )
        self.reset_layout()

    def _inject_sample_nodes(self):
        samples = [
            ("sample_1", "1학기 국어 평가계획", "#수업 #평가", "#38BDF8"),
            ("sample_2", "나이스 학생부 교과학습발달기록", "#나이스 #생기부", "#38BDF8"),
            ("sample_3", "학급 자율활동 진로체험 보고서", "#학급 #진로", "#38BDF8"),
            ("sample_4", "에듀파인 실험실습비 품의", "#에듀파인 #행정", "#38BDF8"),
            ("sample_5", "출결 특기사항 마감 체크리스트", "#나이스 #출결", "#38BDF8"),
        ]
        for s_id, title, tag_str, col in samples:
            tags = tag_str.split()
            self.nodes[s_id] = {
                "id": s_id,
                "type": "note",
                "label": title[:10] + "...",
                "full_title": title,
                "content": f"{title}\n태그: {tag_str}\n옵시디언 지식 연결 샘플 데이터",
                "tags": tags,
                "color": col,
                "size": 9,
                "x": random.uniform(-180, 180),
                "y": random.uniform(-140, 140),
                "vx": 0.0,
                "vy": 0.0,
            }
            for t in tags:
                t_id = f"tag_{t}"
                if t_id not in self.nodes:
                    self.nodes[t_id] = {
                        "id": t_id,
                        "type": "tag",
                        "label": t,
                        "full_title": t,
                        "content": f"태그: {t}",
                        "tags": [t],
                        "color": "#F43F5E",
                        "size": 13,
                        "x": random.uniform(-200, 200),
                        "y": random.uniform(-150, 150),
                        "vx": 0.0,
                        "vy": 0.0,
                    }
                self.edges.append((s_id, t_id, 1.0))

    def reset_layout(self):
        """노드 위치 재분산 및 물리 시뮬레이션 가동"""
        count = len(self.nodes)
        for i, (nid, n) in enumerate(self.nodes.items()):
            angle = (2 * math.pi * i) / max(1, count)
            dist = 140.0 + random.uniform(-40, 40)
            n["x"] = math.cos(angle) * dist
            n["y"] = math.sin(angle) * dist
            n["vx"] = 0.0
            n["vy"] = 0.0
        self._simulation_step = 60
        self.render()

    def _zoom(self, factor: float):
        self.zoom = max(0.3, min(3.0, self.zoom * factor))
        self.render()

    def _start_pan(self, event):
        self.pan_start_x = event.x
        self.pan_start_y = event.y
        self.is_panning = True

    def _pan_move(self, event):
        if self.is_panning:
            self.pan_x += event.x - self.pan_start_x
            self.pan_y += event.y - self.pan_start_y
            self.pan_start_x = event.x
            self.pan_start_y = event.y
            self.render()

    def _on_mouse_down(self, event):
        cx = (self.canvas.winfo_width() / 2) + self.pan_x
        cy = (self.canvas.winfo_height() / 2) + self.pan_y

        clicked = None
        for nid, n in self.nodes.items():
            sx = cx + (n["x"] * self.zoom)
            sy = cy + (n["y"] * self.zoom)
            r = n["size"] * self.zoom + 4
            if (event.x - sx) ** 2 + (event.y - sy) ** 2 <= r ** 2:
                clicked = n
                break

        if clicked:
            self.drag_node_id = clicked["id"]
            if self.on_node_selected:
                self.on_node_selected(clicked)
            else:
                self._show_node_popup(clicked)
        else:
            self.drag_node_id = None
            self._start_pan(event)

    def _on_mouse_drag(self, event):
        if self.drag_node_id and self.drag_node_id in self.nodes:
            cx = (self.canvas.winfo_width() / 2) + self.pan_x
            cy = (self.canvas.winfo_height() / 2) + self.pan_y
            n = self.nodes[self.drag_node_id]
            n["x"] = (event.x - cx) / self.zoom
            n["y"] = (event.y - cy) / self.zoom
            n["vx"] = 0.0
            n["vy"] = 0.0
            self.render()
        elif self.is_panning:
            self._pan_move(event)

    def _on_mouse_up(self, event):
        self.drag_node_id = None
        self.is_panning = False

    def _on_wheel(self, event):
        if event.delta > 0:
            self._zoom(1.1)
        else:
            self._zoom(0.9)

    def _run_physics_tick(self):
        """가벼운 Force-Directed 물리 엔진 시뮬레이션"""
        if not self.winfo_exists():
            return

        if self._simulation_step > 0:
            self._simulation_step -= 1

            # 노드 간 반발력 (Repulsion)
            node_list = list(self.nodes.values())
            k_repulse = 420.0
            for i in range(len(node_list)):
                na = node_list[i]
                for j in range(i + 1, len(node_list)):
                    nb = node_list[j]
                    dx = nb["x"] - na["x"]
                    dy = nb["y"] - na["y"]
                    dist_sq = max(100.0, dx * dx + dy * dy)
                    dist = math.sqrt(dist_sq)
                    force = k_repulse / dist_sq
                    fx = (dx / dist) * force
                    fy = (dy / dist) * force
                    na["vx"] -= fx
                    na["vy"] -= fy
                    nb["vx"] += fx
                    nb["vy"] += fy

            # 엣지 스프링 인력 (Attraction)
            k_spring = 0.035
            target_len = 80.0
            for u, v, _ in self.edges:
                if u in self.nodes and v in self.nodes:
                    na = self.nodes[u]
                    nb = self.nodes[v]
                    dx = nb["x"] - na["x"]
                    dy = nb["y"] - na["y"]
                    dist = max(1.0, math.sqrt(dx * dx + dy * dy))
                    disp = dist - target_len
                    fx = (dx / dist) * disp * k_spring
                    fy = (dy / dist) * disp * k_spring
                    na["vx"] += fx
                    na["vy"] += fy
                    nb["vx"] -= fx
                    nb["vy"] -= fy

            # 중앙 수렴력 (Centering) & 위치 갱신
            damping = 0.72
            for n in node_list:
                if n["id"] == self.drag_node_id:
                    continue
                n["vx"] += (-n["x"] * 0.008)
                n["vy"] += (-n["y"] * 0.008)
                n["vx"] *= damping
                n["vy"] *= damping
                n["x"] += n["vx"]
                n["y"] += n["vy"]

            self.render()
            if self._simulation_step > 0:
                self.after(60, self._run_physics_tick)

    def render(self):
        """그래프 캔버스 렌더링"""
        self.canvas.delete("all")
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w <= 1 or h <= 1:
            return

        cx = (w / 2) + self.pan_x
        cy = (h / 2) + self.pan_y

        # 1. 엣지 선 그리기
        for u, v, _ in self.edges:
            if u in self.nodes and v in self.nodes:
                na = self.nodes[u]
                nb = self.nodes[v]
                x1 = cx + (na["x"] * self.zoom)
                y1 = cy + (na["y"] * self.zoom)
                x2 = cx + (nb["x"] * self.zoom)
                y2 = cy + (nb["y"] * self.zoom)
                self.canvas.create_line(x1, y1, x2, y2, fill="#1E293B", width=1.2)

        # 2. 노드 그리기
        for nid, n in self.nodes.items():
            sx = cx + (n["x"] * self.zoom)
            sy = cy + (n["y"] * self.zoom)
            r = n["size"] * self.zoom

            # 노드 발광 후광
            glow_c = "#0E3E68" if n["type"] == "note" else "#4A1D54"
            self.canvas.create_oval(sx - r - 2, sy - r - 2, sx + r + 2, sy + r + 2, fill=glow_c, outline="")

            # 노드 바디
            self.canvas.create_oval(sx - r, sy - r, sx + r, sy + r, fill=n["color"], outline="#FFFFFF" if n["type"] == "tag" else "")

            # 텍스트 라벨
            label_fg = "#E2E8F0" if n["type"] == "tag" else "#94A3B8"
            f_size = max(7, int(9 * self.zoom))
            self.canvas.create_text(
                sx, sy + r + 8, text=n["label"], fill=label_fg, font=("Pretendard", f_size)
            )

    def _show_node_popup(self, node: Dict[str, Any]):
        top = tk.Toplevel(self)
        top.title(f"노트: {node['full_title']}")
        top.geometry("420x300")
        top.configure(bg="#0B1324")
        top.attributes("-topmost", True)

        hdr = tk.Frame(top, bg="#0B1324", padx=16, pady=12)
        hdr.pack(fill="x")
        tk.Label(hdr, text=f"{'🏷️' if node['type']=='tag' else '📝'} {node['full_title']}", font=("Pretendard", 12, "bold"), fg=Colors.PRIMARY, bg="#0B1324").pack(anchor="w")
        tk.Label(hdr, text=f"연결 태그: {' '.join(node['tags'])}", font=Fonts.TINY, fg=Colors.TEXT_MUTED, bg="#0B1324").pack(anchor="w")

        body = tk.Text(top, bg="#060A14", fg="#E2E8F0", font=("Pretendard", 10), wrap="word", padx=12, pady=10, bd=0)
        body.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        body.insert("1.0", node.get("content", ""))
        body.configure(state="disabled")

    def _add_quick_note(self):
        from tkinter import simpledialog
        title = simpledialog.askstring("새 노트", "메모 제목을 입력하세요 (예: 2학기 문학 지필평가 출제):")
        if not title:
            return
        tag = simpledialog.askstring("태그 입력", "연결할 태그를 입력하세요 (예: #수업 #평가):", initialvalue="#수업")
        memo_manager.add_memo(title, f"{title}\n태그: {tag or '#메모'}")
        self.load_graph_data()
