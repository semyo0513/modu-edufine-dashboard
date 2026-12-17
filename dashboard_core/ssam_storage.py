import os
import re
import json
import uuid
import copy
from datetime import datetime
from typing import Dict, List, Any, Optional
import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side

APP_DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "edufine-dashboard")
DATA_DIR = os.path.join(APP_DATA_DIR, 'ssam_data')
TIMETABLE_FILE = os.path.join(DATA_DIR, 'timetable.json')
CHANGES_FILE = os.path.join(DATA_DIR, 'changes.json')
CONFIG_FILE = os.path.join(DATA_DIR, 'config.json')

class Storage:
    def __init__(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        self.config = self._load_json(CONFIG_FILE, {
            'schoolName': '경남중학교',
            'schoolCode': '7001234',
            'lastUpdated': datetime.now().isoformat()
        })
        self.timetable_data = self._load_json(TIMETABLE_FILE, None)
        self.changes = self._load_json(CHANGES_FILE, [])

    def _load_json(self, path: str, default: Any) -> Any:
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading {path}: {e}")
        return default

    def _save_json(self, path: str, data: Any):
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def save_timetable(self, timetable_data: Dict[str, Any]):
        self.timetable_data = timetable_data
        self._save_json(TIMETABLE_FILE, timetable_data)

    def save_config(self, school_name: str, school_code: str):
        self.config['schoolName'] = school_name
        self.config['schoolCode'] = school_code
        self.config['lastUpdated'] = datetime.now().isoformat()
        self._save_json(CONFIG_FILE, self.config)

    def get_info(self) -> Dict[str, Any]:
        if not self.timetable_data:
            return {
                'initialized': False,
                'schoolName': self.config.get('schoolName', '경남중학교'),
                'schoolCode': self.config.get('schoolCode', '7001234'),
                'teacherCount': 0,
                'classCount': 0,
                'classList': [],
                'teacherList': []
            }

        return {
            'initialized': True,
            'schoolName': self.config.get('schoolName', '경남중학교'),
            'schoolCode': self.config.get('schoolCode', '7001234'),
            'dateInfo': self.timetable_data.get('dateInfo', ''),
            'teacherCount': len(self.timetable_data.get('teacherList', [])),
            'classCount': len(self.timetable_data.get('classList', [])),
            'grades': self.timetable_data.get('grades', []),
            'classList': [
                {
                    'grade': c['grade'],
                    'classNum': c['classNum'],
                    'classKey': c['classKey'],
                    'displayName': c['displayName']
                }
                for c in self.timetable_data.get('classList', [])
            ],
            'teacherList': self.timetable_data.get('teacherList', []),
            'subjectList': self.timetable_data.get('subjectList', []),
            'activeChangesCount': len(self.changes)
        }

    def get_changes(self) -> List[Dict[str, Any]]:
        return self.changes

    def add_change(self, change_data: Dict[str, Any]) -> Dict[str, Any]:
        change_id = f"chg_{uuid.uuid4().hex[:8]}"
        change_entry = {
            'id': change_id,
            'createdAt': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            **change_data
        }
        self.changes.append(change_entry)
        self._save_json(CHANGES_FILE, self.changes)
        return change_entry

    def delete_change(self, change_id: str) -> bool:
        initial_len = len(self.changes)
        self.changes = [c for c in self.changes if c.get('id') != change_id]
        if len(self.changes) < initial_len:
            self._save_json(CHANGES_FILE, self.changes)
            return True
        return False

    def clear_changes(self):
        self.changes = []
        self._save_json(CHANGES_FILE, self.changes)

    def get_effective_class_timetable(self, grade: int, class_num: int) -> Dict[str, Any]:
        if not self.timetable_data:
            return {'schedule': {}}

        class_key = f"{grade}-{class_num}"
        raw_class = self.timetable_data.get('classes', {}).get(class_key)
        if not raw_class:
            return {'classKey': class_key, 'schedule': {}}

        # deepcopy
        schedule = copy.deepcopy(raw_class['schedule'])

        # 변경사항 적용
        for chg in self.changes:
            chg_type = chg.get('type')  # 'substitute', 'swap', 'absence'
            day = chg.get('day')
            period = str(chg.get('period'))

            if chg_type == 'substitute':
                # 보강/대체
                if chg.get('grade') == grade and chg.get('classNum') == class_num:
                    slots = schedule.get(day, {}).get(period, [])
                    for slot in slots:
                        if slot.get('teacherId') == chg.get('originalTeacherId'):
                            slot['isChanged'] = True
                            slot['changeType'] = 'substitute'
                            slot['originalTeacherName'] = chg.get('originalTeacherName')
                            slot['teacherId'] = chg.get('substituteTeacherId')
                            slot['teacherName'] = chg.get('substituteTeacherName')
                            slot['reason'] = chg.get('reason')
                            slot['detailReason'] = chg.get('detailReason', '')
                            slot['changeId'] = chg.get('id')

            elif chg_type == 'absence':
                # 결강 / 자습
                if chg.get('grade') == grade and chg.get('classNum') == class_num:
                    slots = schedule.get(day, {}).get(period, [])
                    for slot in slots:
                        if slot.get('teacherId') == chg.get('originalTeacherId'):
                            slot['isChanged'] = True
                            slot['changeType'] = 'absence'
                            slot['originalSubject'] = slot.get('subject')
                            slot['subject'] = '결강(자습)'
                            slot['reason'] = chg.get('reason')
                            slot['detailReason'] = chg.get('detailReason', '')
                            slot['changeId'] = chg.get('id')

            elif chg_type == 'swap':
                # 수업 맞교환
                slot_a = chg.get('slotA', {})
                slot_b = chg.get('slotB', {})

                # Check if slotA applies to this class
                if slot_a.get('grade') == grade and slot_a.get('classNum') == class_num:
                    s_day = slot_a.get('day')
                    s_period = str(slot_a.get('period'))
                    slots = schedule.get(s_day, {}).get(s_period, [])
                    for slot in slots:
                        if slot.get('teacherId') == slot_a.get('teacherId'):
                            slot['isChanged'] = True
                            slot['changeType'] = 'swap'
                            slot['swapWith'] = f"{slot_b.get('day')} {slot_b.get('period')}교시 {slot_b.get('subject')}({slot_b.get('teacherName')})"
                            slot['subject'] = slot_b.get('subject')
                            slot['teacherId'] = slot_b.get('teacherId')
                            slot['teacherName'] = slot_b.get('teacherName')
                            slot['reason'] = chg.get('reason')
                            slot['changeId'] = chg.get('id')

                # Check if slotB applies to this class
                if slot_b.get('grade') == grade and slot_b.get('classNum') == class_num:
                    s_day = slot_b.get('day')
                    s_period = str(slot_b.get('period'))
                    slots = schedule.get(s_day, {}).get(s_period, [])
                    for slot in slots:
                        if slot.get('teacherId') == slot_b.get('teacherId'):
                            slot['isChanged'] = True
                            slot['changeType'] = 'swap'
                            slot['swapWith'] = f"{slot_a.get('day')} {slot_a.get('period')}교시 {slot_a.get('subject')}({slot_a.get('teacherName')})"
                            slot['subject'] = slot_a.get('subject')
                            slot['teacherId'] = slot_a.get('teacherId')
                            slot['teacherName'] = slot_a.get('teacherName')
                            slot['reason'] = chg.get('reason')
                            slot['changeId'] = chg.get('id')

        return {
            'classKey': class_key,
            'grade': grade,
            'classNum': class_num,
            'displayName': raw_class.get('displayName', f"{grade}학년 {class_num}반"),
            'schedule': schedule
        }

    def get_effective_teacher_timetable(self, teacher_id: str) -> Dict[str, Any]:
        if not self.timetable_data:
            return {'schedule': {}}

        raw_teacher = self.timetable_data.get('teachers', {}).get(teacher_id)
        if not raw_teacher:
            return {'teacherId': teacher_id, 'schedule': {}}

        schedule = copy.deepcopy(raw_teacher['schedule'])

        # 변경사항 적용
        for chg in self.changes:
            chg_type = chg.get('type')
            day = chg.get('day')
            period = str(chg.get('period'))

            if chg_type == 'substitute':
                # 본인이 원래 교사였던 경우 -> 보강으로 다른 교사가 대신함
                if chg.get('originalTeacherId') == teacher_id:
                    slots = schedule.get(day, {}).get(period, [])
                    for slot in slots:
                        slot['isChanged'] = True
                        slot['changeType'] = 'substitute_out'
                        slot['substituteTeacherName'] = chg.get('substituteTeacherName')
                        slot['reason'] = chg.get('reason')
                        slot['detailReason'] = chg.get('detailReason', '')
                        slot['changeId'] = chg.get('id')

                # 본인이 보강 교사로 들어가는 경우 -> 시간표에 보강 수업 추가!
                elif chg.get('substituteTeacherId') == teacher_id:
                    new_slot = {
                        'grade': chg.get('grade'),
                        'classNum': chg.get('classNum'),
                        'classKey': f"{chg.get('grade')}-{chg.get('classNum')}",
                        'subject': f"{chg.get('subject')}(보강)",
                        'teacherId': teacher_id,
                        'teacherName': raw_teacher.get('name'),
                        'day': day,
                        'period': int(period),
                        'raw': f"{chg.get('grade')}학년 {chg.get('subject')}({chg.get('classNum')})",
                        'isChanged': True,
                        'changeType': 'substitute_in',
                        'originalTeacherName': chg.get('originalTeacherName'),
                        'reason': chg.get('reason'),
                        'detailReason': chg.get('detailReason', ''),
                        'changeId': chg.get('id')
                    }
                    schedule[day][period].append(new_slot)

            elif chg_type == 'absence':
                # 결강 처리
                if chg.get('originalTeacherId') == teacher_id:
                    slots = schedule.get(day, {}).get(period, [])
                    for slot in slots:
                        slot['isChanged'] = True
                        slot['changeType'] = 'absence'
                        slot['reason'] = chg.get('reason')
                        slot['detailReason'] = chg.get('detailReason', '')
                        slot['changeId'] = chg.get('id')

            elif chg_type == 'swap':
                # 맞교환
                slot_a = chg.get('slotA', {})
                slot_b = chg.get('slotB', {})

                # teacher A
                if slot_a.get('teacherId') == teacher_id:
                    a_day = slot_a.get('day')
                    a_period = str(slot_a.get('period'))
                    slots = schedule.get(a_day, {}).get(a_period, [])
                    for slot in slots:
                        slot['isChanged'] = True
                        slot['changeType'] = 'swap_moved'
                        slot['note'] = f"-> {slot_b.get('day')} {slot_b.get('period')}교시로 교체"
                        slot['reason'] = chg.get('reason')
                        slot['changeId'] = chg.get('id')

                # teacher B
                if slot_b.get('teacherId') == teacher_id:
                    b_day = slot_b.get('day')
                    b_period = str(slot_b.get('period'))
                    slots = schedule.get(b_day, {}).get(b_period, [])
                    for slot in slots:
                        slot['isChanged'] = True
                        slot['changeType'] = 'swap_moved'
                        slot['note'] = f"-> {slot_a.get('day')} {slot_a.get('period')}교시로 교체"
                        slot['reason'] = chg.get('reason')
                        slot['changeId'] = chg.get('id')

        return {
            'teacherId': teacher_id,
            'name': raw_teacher.get('name'),
            'displayName': raw_teacher.get('displayName'),
            'totalLessons': raw_teacher.get('totalLessons'),
            'schedule': schedule
        }

    def find_substitute_candidates(self, day: str, period: int, original_teacher_id: str) -> List[Dict[str, Any]]:
        """
        특정 요일, 특정 교시에 '수업이 없는(공강인)' 교사 목록을 찾아 추천합니다.
        동일 과목 교사를 상위에 배치하고 주당 수업 시수 오름차순 정렬.
        """
        if not self.timetable_data:
            return []

        p_str = str(period)
        candidates = []

        # 원 교사 정보 파악 (담당 과목 파악)
        orig_teacher = self.timetable_data.get('teachers', {}).get(original_teacher_id)
        orig_subjects = set()
        if orig_teacher:
            for d in orig_teacher['schedule']:
                for p in orig_teacher['schedule'][d]:
                    for lesson in orig_teacher['schedule'][d][p]:
                        orig_subjects.add(lesson.get('subject'))

        for t_id, t_data in self.timetable_data.get('teachers', {}).items():
            if t_id == original_teacher_id:
                continue

            # 해당 요일/교시의 실질적 수업 여부 확인
            eff_sched = self.get_effective_teacher_timetable(t_id)['schedule']
            busy_slots = eff_sched.get(day, {}).get(p_str, [])

            # 결강(absence)이 아니거나 본인이 보강 들어가는 수업이 있다면 바쁨
            active_lessons = [s for s in busy_slots if s.get('changeType') not in ['absence', 'substitute_out']]
            if not active_lessons:
                # 공강임!
                # 교사가 담당하는 과목들 추출
                t_subjects = set()
                for d in t_data['schedule']:
                    for p in t_data['schedule'][d]:
                        for lesson in t_data['schedule'][d][p]:
                            t_subjects.add(lesson.get('subject'))

                is_same_subject = bool(orig_subjects.intersection(t_subjects))

                candidates.append({
                    'id': t_id,
                    'name': t_data['name'],
                    'displayName': t_data['displayName'],
                    'isSameSubject': is_same_subject,
                    'matchedSubjects': list(orig_subjects.intersection(t_subjects)),
                    'totalLessons': t_data['totalLessons'],
                    'subjects': list(t_subjects)
                })

        # 동일 교과 우선 -> 주당 수업 시수 적은 교사 우선
        candidates.sort(key=lambda x: (not x['isSameSubject'], x['totalLessons']))
        return candidates

    def recommend_meeting_slots(self, teacher_ids: List[str]) -> List[Dict[str, Any]]:
        """
        선택한 교사 전원 또는 다수가 수업이 없는 공강 시간을 탐색하여 추천합니다.
        월~금 1~8교시 전체를 검사하여 공강자 수가 많은 순으로 랭킹 반환.
        """
        if not self.timetable_data or not teacher_ids:
            return []

        days = ['월', '화', '수', '목', '금']
        total_selected = len(teacher_ids)

        teacher_schedules = {}
        for t_id in teacher_ids:
            teacher_schedules[t_id] = self.get_effective_teacher_timetable(t_id)

        results = []

        for day in days:
            for p in range(1, 9):
                p_str = str(p)
                free_teachers = []
                busy_teachers = []

                for t_id in teacher_ids:
                    t_info = teacher_schedules.get(t_id, {})
                    sched = t_info.get('schedule', {})
                    slots = sched.get(day, {}).get(p_str, [])
                    active_slots = [s for s in slots if s.get('changeType') not in ['absence', 'substitute_out']]

                    if not active_slots:
                        free_teachers.append({
                            'id': t_id,
                            'name': t_info.get('name')
                        })
                    else:
                        busy_teachers.append({
                            'id': t_id,
                            'name': t_info.get('name'),
                            'lesson': active_slots[0].get('raw', active_slots[0].get('subject', '수업'))
                        })

                free_count = len(free_teachers)
                busy_count = len(busy_teachers)
                ratio = round((free_count / total_selected) * 100, 1)

                is_perfect = (free_count == total_selected)

                results.append({
                    'day': day,
                    'period': p,
                    'freeCount': free_count,
                    'busyCount': busy_count,
                    'total': total_selected,
                    'freeRatio': ratio,
                    'isPerfect': is_perfect,
                    'freeTeachers': free_teachers,
                    'busyTeachers': busy_teachers
                })

        # 공강 교사 수 내림차순, 오후(협의회 선호 5~7교시 우선) 등
        results.sort(key=lambda x: (-x['freeCount'], -x['period'] if 4 <= x['period'] <= 7 else x['period']))
        return results

    def update_single_slot(self, class_key: str, day: str, period: int, subject: str, teacher_id: str, teacher_name: str):
        """
        관리자용 특정 교시 직접 수정 기능
        """
        if not self.timetable_data:
            return False

        p_str = str(period)
        m = re.match(r'^(\d+)-(\d+)$', class_key)
        if not m:
            return False
        grade, class_num = int(m.group(1)), int(m.group(2))

        # 1. Update in classes
        class_obj = self.timetable_data.get('classes', {}).get(class_key)
        if class_obj:
            new_lesson = {
                'grade': grade,
                'classNum': class_num,
                'classKey': class_key,
                'subject': subject,
                'teacherId': teacher_id,
                'teacherName': teacher_name,
                'day': day,
                'period': period,
                'raw': f"{grade}학년 {subject}({class_num})"
            }
            class_obj['schedule'][day][p_str] = [new_lesson]

        # 2. Update in teachers
        # remove old lesson if any
        for t_k, t_val in self.timetable_data.get('teachers', {}).items():
            curr_slots = t_val['schedule'][day][p_str]
            t_val['schedule'][day][p_str] = [
                s for s in curr_slots if not (s.get('grade') == grade and s.get('classNum') == class_num)
            ]

        # assign to new teacher
        self.save_timetable(self.timetable_data)
        return True

    def get_memos(self) -> List[Dict[str, Any]]:
        memos_file = os.path.join(DATA_DIR, 'memos.json')
        return self._load_json(memos_file, [
            {
                'id': 'memo_default_1',
                'title': '2학기 2차 지필평가 일정 안내',
                'content': '지필평가 기간: 11월 4일(수) ~ 11월 6일(금), 출제원안 마감일 10월 23일까지',
                'category': '학사일정',
                'date': '2026-10-16'
            },
            {
                'id': 'memo_default_2',
                'title': '수업 변경 및 보강 대장 입력 협조',
                'content': '출장 및 연가로 인한 수업 변경은 최소 1일 전 본 시스템에 등록해 주시기 바랍니다.',
                'category': '교무공지',
                'date': '2026-10-16'
            }
        ])

    def add_memo(self, title: str, content: str, category: str = '일반') -> Dict[str, Any]:
        memos = self.get_memos()
        new_memo = {
            'id': f"memo_{uuid.uuid4().hex[:8]}",
            'title': title,
            'content': content,
            'category': category,
            'date': datetime.now().strftime('%Y-%m-%d')
        }
        memos.insert(0, new_memo)
        memos_file = os.path.join(DATA_DIR, 'memos.json')
        self._save_json(memos_file, memos)
        return new_memo

    def delete_memo(self, memo_id: str) -> bool:
        memos = self.get_memos()
        new_memos = [m for m in memos if m.get('id') != memo_id]
        if len(new_memos) < len(memos):
            memos_file = os.path.join(DATA_DIR, 'memos.json')
            self._save_json(memos_file, new_memos)
            return True
        return False

    def get_dashboard_summary(self, day: Optional[str] = None, period: Optional[int] = None) -> Dict[str, Any]:
        """
        종합 관제 대시보드 요약 정보:
        - 현재 지정 요일/교시 실시간 학급별 수업 현황
        - 수업 중인 교사 vs 공강 교사
        - 보강 누적 순위(보강 대장 공정성 통계)
        - 오늘의 변경 피드
        """
        if not self.timetable_data:
            return {'initialized': False}

        # 요일 결정 (기본값: 오늘 요일이 월~금이면 해당 요일, 아니면 '월')
        days_map = {0: '월', 1: '화', 2: '수', 3: '목', 4: '금'}
        curr_weekday = datetime.now().weekday()
        if not day or day not in ['월', '화', '수', '목', '금']:
            day = days_map.get(curr_weekday, '월')

        # 교시 결정 (기본 3교시)
        if not period or not (1 <= period <= 8):
            period = 3

        p_str = str(period)

        # 1. 29개 학급의 실시간 현재 수업 상태 매핑
        classes_status = []
        for c in self.timetable_data.get('classList', []):
            grade, c_num = c['grade'], c['classNum']
            eff_class = self.get_effective_class_timetable(grade, c_num)
            slots = eff_class['schedule'].get(day, {}).get(p_str, [])
            if slots:
                slot = slots[0]
                classes_status.append({
                    'classKey': f"{grade}-{c_num}",
                    'displayName': f"{grade}-{c_num}",
                    'grade': grade,
                    'classNum': c_num,
                    'hasLesson': True,
                    'subject': slot.get('subject'),
                    'teacherName': slot.get('teacherName'),
                    'teacherId': slot.get('teacherId'),
                    'isChanged': slot.get('isChanged', False),
                    'changeType': slot.get('changeType', ''),
                    'reason': slot.get('reason', '')
                })
            else:
                classes_status.append({
                    'classKey': f"{grade}-{c_num}",
                    'displayName': f"{grade}-{c_num}",
                    'grade': grade,
                    'classNum': c_num,
                    'hasLesson': False,
                    'subject': '수업 없음',
                    'teacherName': '-',
                    'teacherId': '',
                    'isChanged': False
                })

        # 2. 교사 수업 중 vs 공강 집계
        total_teachers = len(self.timetable_data.get('teacherList', []))
        busy_teachers = []
        free_teachers = []

        for t in self.timetable_data.get('teacherList', []):
            t_id = t['id']
            eff_t = self.get_effective_teacher_timetable(t_id)
            slots = eff_t['schedule'].get(day, {}).get(p_str, [])
            active = [s for s in slots if s.get('changeType') not in ['absence', 'substitute_out']]
            if active:
                s = active[0]
                busy_teachers.append({
                    'id': t_id,
                    'name': t['name'],
                    'lesson': f"{s.get('grade')}-{s.get('classNum')} {s.get('subject')}",
                    'isChanged': s.get('isChanged', False)
                })
            else:
                free_teachers.append({
                    'id': t_id,
                    'name': t['name']
                })

        # 3. 보강 누적 순위 (누가 보강을 몇 번 들어갔는지 집계)
        sub_counts: Dict[str, Dict[str, Any]] = {}
        for chg in self.changes:
            if chg.get('type') == 'substitute':
                sub_id = chg.get('substituteTeacherId')
                sub_name = chg.get('substituteTeacherName')
                if sub_id:
                    if sub_id not in sub_counts:
                        sub_counts[sub_id] = {'id': sub_id, 'name': sub_name, 'count': 0, 'history': []}
                    sub_counts[sub_id]['count'] += 1
                    sub_counts[sub_id]['history'].append(chg)

        sub_leaderboard = sorted(sub_counts.values(), key=lambda x: -x['count'])

        # 4. 오늘의 변경 사항들
        today_changes = [c for c in self.changes if c.get('day') == day]

        # 5. 총 주간 수업 시수 계산
        total_weekly_lessons = sum(t.get('totalLessons', 0) for t in self.timetable_data.get('teacherList', []))

        return {
            'day': day,
            'period': period,
            'totalTeachers': total_teachers,
            'totalClasses': len(self.timetable_data.get('classList', [])),
            'totalWeeklyLessons': total_weekly_lessons,
            'currentBusyCount': len(busy_teachers),
            'currentFreeCount': len(free_teachers),
            'activeChangesCount': len(self.changes),
            'todayChangesCount': len(today_changes),
            'classesStatus': classes_status,
            'busyTeachers': busy_teachers,
            'freeTeachers': free_teachers,
            'subLeaderboard': sub_leaderboard,
            'todayChanges': today_changes
        }

    def get_workload_analytics(self) -> Dict[str, Any]:
        """
        교과별 시수, 교사별 시수 통계 분석
        """
        if not self.timetable_data:
            return {}

        teachers = self.timetable_data.get('teacherList', [])

        # 교과별 집계
        subject_counts: Dict[str, int] = {}
        day_counts: Dict[str, int] = {'월': 0, '화': 0, '수': 0, '목': 0, '금': 0}

        for t_k, t_data in self.timetable_data.get('teachers', {}).items():
            for d, p_dict in t_data['schedule'].items():
                for p, slots in p_dict.items():
                    for slot in slots:
                        subj = slot.get('subject', '기타')
                        subject_counts[subj] = subject_counts.get(subj, 0) + 1
                        day_counts[d] = day_counts.get(d, 0) + 1

        sorted_subjects = sorted(subject_counts.items(), key=lambda x: -x[1])

        # 교사 시수 랭킹
        sorted_teachers_by_lessons = sorted(teachers, key=lambda x: -x.get('totalLessons', 0))

        # 시수 구간별 분포 (20이상, 16~19, 12~15, 12미만)
        ranges = {'20시간 이상': 0, '16~19시간': 0, '12~15시간': 0, '12시간 미만': 0}
        for t in teachers:
            l = t.get('totalLessons', 0)
            if l >= 20:
                ranges['20시간 이상'] += 1
            elif l >= 16:
                ranges['16~19시간'] += 1
            elif l >= 12:
                ranges['12~15시간'] += 1
            else:
                ranges['12시간 미만'] += 1

        return {
            'topSubjects': [{'subject': s, 'count': c} for s, c in sorted_subjects[:10]],
            'dayCounts': day_counts,
            'workloadRanges': ranges,
            'topTeachers': sorted_teachers_by_lessons[:8],
            'bottomTeachers': sorted_teachers_by_lessons[-8:][::-1],
            'averageLessons': round(sum(t.get('totalLessons', 0) for t in teachers) / max(len(teachers), 1), 1)
        }

    def get_special_room_timetables(self) -> Dict[str, Any]:
        """
        특별실(과학실, 컴퓨터실, 음악실, 미술실, 체육관 등) 시간표 자동 매핑
        """
        if not self.timetable_data:
            return {}

        rooms = {
            '과학실': {'keywords': ['과학', '실험'], 'schedule': {d: {str(p): [] for p in range(1, 9)} for d in ['월', '화', '수', '목', '금']}},
            '컴퓨터/정보실': {'keywords': ['컴퓨터', '정보', '피지컬컴퓨팅'], 'schedule': {d: {str(p): [] for p in range(1, 9)} for d in ['월', '화', '수', '목', '금']}},
            '음악실': {'keywords': ['음악'], 'schedule': {d: {str(p): [] for p in range(1, 9)} for d in ['월', '화', '수', '목', '금']}},
            '미술실': {'keywords': ['미술'], 'schedule': {d: {str(p): [] for p in range(1, 9)} for d in ['월', '화', '수', '목', '금']}},
            '체육관/운동장': {'keywords': ['체육', '스포츠'], 'schedule': {d: {str(p): [] for p in range(1, 9)} for d in ['월', '화', '수', '목', '금']}},
            '기술가정실': {'keywords': ['기술', '가정'], 'schedule': {d: {str(p): [] for p in range(1, 9)} for d in ['월', '화', '수', '목', '금']}},
        }

        # 전체 학급 시간표 순회
        for c in self.timetable_data.get('classList', []):
            grade, c_num = c['grade'], c['classNum']
            eff_class = self.get_effective_class_timetable(grade, c_num)
            for d in ['월', '화', '수', '목', '금']:
                for p in range(1, 9):
                    p_str = str(p)
                    slots = eff_class['schedule'].get(d, {}).get(p_str, [])
                    for slot in slots:
                        subj = slot.get('subject', '')
                        for room_name, room_info in rooms.items():
                            if any(k in subj for k in room_info['keywords']):
                                room_info['schedule'][d][p_str].append({
                                    'grade': grade,
                                    'classNum': c_num,
                                    'displayName': f"{grade}-{c_num}",
                                    'subject': subj,
                                    'teacherName': slot.get('teacherName')
                                })

        return {
            'roomList': list(rooms.keys()),
            'rooms': rooms
        }

