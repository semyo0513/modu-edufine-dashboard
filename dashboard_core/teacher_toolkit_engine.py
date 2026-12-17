# -*- coding: utf-8 -*-
"""모두의 대시보드 - 교사용 스마트 툴킷 엔진 (teacher_toolkit_engine.py)
1. 스마트 교실 자리배치 (남녀 교차, 시력/앞자리 배려, 기피 학생 분리, 고정석 지원)
2. 수업 집중 원형 타이머 & 스톱워치
3. 랜덤 발표자 추첨 룰렛 & 스마트 모둠(조) 편성기
"""
import random
import json
import os
from typing import List, Dict, Any, Tuple, Optional, Set


class SeatingManager:
    """스마트 교실 자리배치 관리자"""

    def __init__(self, cols: int = 6, rows: int = 5):
        self.cols = cols
        self.rows = rows
        self.grid: List[List[Optional[Dict[str, Any]]]] = [[None for _ in range(cols)] for _ in range(rows)]
        self.fixed_seats: Dict[Tuple[int, int], str] = {}  # (r, c) -> student_id (특정 위치 고정석)
        self.excluded_seats: Set[Tuple[int, int]] = set()  # (r, c) -> 배정 제외 좌석(좌석 없앰)
        self.front_students: Set[str] = set()              # 앞자리(1~2열) 우선 학생 ID
        self.avoid_pairs: List[Tuple[str, str]] = []       # 인접 기피 학생 ID 쌍
        self.gender_mode: str = "ALTERNATE"                # "NONE", "ALTERNATE", "SEPARATE_COL"

    def set_grid_size(self, cols: int, rows: int):
        self.cols = max(1, cols)
        self.rows = max(1, rows)
        self.grid = [[None for _ in range(self.cols)] for _ in range(self.rows)]
        # 유효 범위 벗어난 고정석 및 제외석 제거
        self.fixed_seats = {pos: sid for pos, sid in self.fixed_seats.items() if pos[0] < self.rows and pos[1] < self.cols}
        self.excluded_seats = {pos for pos in self.excluded_seats if pos[0] < self.rows and pos[1] < self.cols}

    def toggle_excluded_seat(self, r: int, c: int) -> bool:
        """좌석 배정 제외(없앰) / 복구 토글. 제외 상태가 되면 True 반환"""
        pos = (r, c)
        if pos in self.excluded_seats:
            self.excluded_seats.remove(pos)
            return False
        else:
            self.excluded_seats.add(pos)
            self.fixed_seats.pop(pos, None)
            return True

    def clear_excluded_seats(self):
        self.excluded_seats.clear()

    def fix_seat(self, r: int, c: int, student_id: str):
        if 0 <= r < self.rows and 0 <= c < self.cols:
            self.fixed_seats[(r, c)] = student_id

    def clear_fixed_seat(self, r: int, c: int):
        self.fixed_seats.pop((r, c), None)

    def add_front_student(self, student_id: str):
        self.front_students.add(student_id)

    def remove_front_student(self, student_id: str):
        self.front_students.discard(student_id)

    def add_avoid_pair(self, s1: str, s2: str):
        if s1 and s2 and s1 != s2:
            pair = tuple(sorted([s1, s2]))
            if pair not in self.avoid_pairs:
                self.avoid_pairs.append(pair)

    def remove_avoid_pair(self, s1: str, s2: str):
        pair = tuple(sorted([s1, s2]))
        if pair in self.avoid_pairs:
            self.avoid_pairs.remove(pair)

    def _is_adjacent(self, pos1: Tuple[int, int], pos2: Tuple[int, int]) -> bool:
        """가로, 세로, 대각선 인접 여부 판단"""
        r1, c1 = pos1
        r2, c2 = pos2
        return abs(r1 - r2) <= 1 and abs(c1 - c2) <= 1

    def generate_seating(self, students: List[Dict[str, Any]], max_attempts: int = 100) -> List[List[Optional[Dict[str, Any]]]]:
        """
        제약조건(고정석, 앞자리 배려, 기피 학생 분리, 성별 규칙)을 만족하는 최적의 자리배치 산출
        """
        total_capacity = self.cols * self.rows
        if len(students) > total_capacity:
            # 좌석 수 자동 확장
            self.rows = (len(students) + self.cols - 1) // self.cols
            self.grid = [[None for _ in range(self.cols)] for _ in range(self.rows)]

        student_map = {s["id"]: s for s in students}
        best_grid = None
        best_violations = 999999

        for attempt in range(max_attempts):
            curr_grid: List[List[Optional[Dict[str, Any]]]] = [[None for _ in range(self.cols)] for _ in range(self.rows)]
            assigned_students = set()

            # 1. 고정석 배치
            for (r, c), sid in self.fixed_seats.items():
                if sid in student_map:
                    curr_grid[r][c] = student_map[sid]
                    assigned_students.add(sid)

            # 2. 앞자리(1~2열) 우선 학생 분류
            unassigned = [s for s in students if s["id"] not in assigned_students]
            front_pool = [s for s in unassigned if s["id"] in self.front_students]
            other_pool = [s for s in unassigned if s["id"] not in self.front_students]
            random.shuffle(front_pool)
            random.shuffle(other_pool)

            # 앞자리(행 0~1) 빈 좌석 목록 (제외석 제외)
            front_seats = [
                (r, c) for r in range(min(2, self.rows)) for c in range(self.cols)
                if curr_grid[r][c] is None and (r, c) not in self.excluded_seats
            ]
            random.shuffle(front_seats)

            for s in front_pool:
                if front_seats:
                    r, c = front_seats.pop()
                    curr_grid[r][c] = s
                    assigned_students.add(s["id"])
                else:
                    other_pool.append(s)

            # 3. 나머지 좌석 배치 (제외석 제외 & 성별 고려 셔플)
            remaining_seats = [
                (r, c) for r in range(self.rows) for c in range(self.cols)
                if curr_grid[r][c] is None and (r, c) not in self.excluded_seats
            ]
            random.shuffle(remaining_seats)

            # 성별 교차 정렬 시도
            if self.gender_mode == "ALTERNATE":
                males = [s for s in other_pool if s.get("gender") == "M"]
                females = [s for s in other_pool if s.get("gender") == "F"]
                others = [s for s in other_pool if s.get("gender") not in ("M", "F")]
                random.shuffle(males)
                random.shuffle(females)
                random.shuffle(others)

                # 교차 리스트 병합
                interleaved = []
                while males or females:
                    if males:
                        interleaved.append(males.pop())
                    if females:
                        interleaved.append(females.pop())
                interleaved.extend(others)
                other_pool = interleaved

            for seat in remaining_seats:
                if other_pool:
                    r, c = seat
                    curr_grid[r][c] = other_pool.pop(0)

            # 4. 페널티(제약조건 위반) 평가
            violations = 0
            pos_by_id = {}
            for r in range(self.rows):
                for c in range(self.cols):
                    st = curr_grid[r][c]
                    if st:
                        pos_by_id[st["id"]] = (r, c)

            # 기피 쌍 인접 체크
            for s1, s2 in self.avoid_pairs:
                if s1 in pos_by_id and s2 in pos_by_id:
                    if self._is_adjacent(pos_by_id[s1], pos_by_id[s2]):
                        violations += 10

            # 앞자리 우선 대상자가 3행 이상인 경우
            for sid in self.front_students:
                if sid in pos_by_id and pos_by_id[sid][0] >= 2:
                    violations += 2

            if violations < best_violations:
                best_violations = violations
                best_grid = curr_grid
                if violations == 0:
                    break

        self.grid = best_grid or curr_grid
        return self.grid

    def export_to_text(self) -> str:
        """자리배치도를 텍스트 표로 변환"""
        lines = []
        lines.append("=" * (self.cols * 14 + 1))
        lines.append(f"{'[ 교 탁 ]':^{self.cols * 14}}")
        lines.append("=" * (self.cols * 14 + 1))

        for r in range(self.rows):
            row_str = " | ".join(
                f"{self.grid[r][c]['name'][:5]:^8}" if self.grid[r][c] else "  [빈자리]  "
                for c in range(self.cols)
            )
            lines.append(f"| {row_str} |")
            lines.append("-" * (self.cols * 14 + 1))

        return "\n".join(lines)


class ClassroomGroupManager:
    """스마트 모둠(조) 편성 및 발표자 랜덤 뽑기"""

    @staticmethod
    def pick_random_students(
        students: List[Dict[str, Any]],
        count: int = 1,
        exclude_ids: Optional[Set[str]] = None
    ) -> List[Dict[str, Any]]:
        """발표자 랜덤 뽑기"""
        pool = [s for s in students if not exclude_ids or s["id"] not in exclude_ids]
        if not pool:
            return []
        count = min(count, len(pool))
        return random.sample(pool, count)

    @staticmethod
    def divide_into_groups(
        students: List[Dict[str, Any]],
        num_groups: int = 4,
        balance_gender: bool = True
    ) -> Dict[int, List[Dict[str, Any]]]:
        """
        학생들을 균등한 성별 비율로 지정된 수의 모둠으로 자동 분할
        """
        groups: Dict[int, List[Dict[str, Any]]] = {i + 1: [] for i in range(num_groups)}
        if not students:
            return groups

        if balance_gender:
            males = [s for s in students if s.get("gender") == "M"]
            females = [s for s in students if s.get("gender") == "F"]
            others = [s for s in students if s.get("gender") not in ("M", "F")]
            random.shuffle(males)
            random.shuffle(females)
            random.shuffle(others)

            # 남학생 균등 배분
            for idx, s in enumerate(males):
                gid = (idx % num_groups) + 1
                groups[gid].append(s)

            # 여학생 반대 방향 균등 배분
            for idx, s in enumerate(females):
                gid = num_groups - (idx % num_groups)
                groups[gid].append(s)

            # 기타 학생 배분
            for idx, s in enumerate(others):
                # 가장 인원 적은 모둠에 배정
                smallest_gid = min(groups.keys(), key=lambda g: len(groups[g]))
                groups[smallest_gid].append(s)
        else:
            pool = list(students)
            random.shuffle(pool)
            for idx, s in enumerate(pool):
                gid = (idx % num_groups) + 1
                groups[gid].append(s)

        return groups
