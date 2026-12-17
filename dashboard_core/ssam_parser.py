import os
import re
import openpyxl
from typing import Dict, List, Any, Tuple

DAYS = ['월', '화', '수', '목', '금']
DAY_COLS = {
    '월': list(range(4, 12)),
    '화': list(range(12, 20)),
    '수': list(range(20, 28)),
    '목': list(range(28, 36)),
    '금': list(range(36, 44)),
}

SUBJECT_PATTERN = re.compile(r'^(\d+)학년\s+(.+?)\((\d+)\)$')
TEACHER_PATTERN = re.compile(r'^(.*?)\((.*?)\)$')

def parse_nice_excel(file_path: str) -> Dict[str, Any]:
    """
    나이스 시간표 엑셀 파일(전체_시간표_나이스.xlsx)을 파싱하여
    교사별 시간표, 학급별 시간표, 메타데이터를 반환합니다.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"파일을 찾을 수 없습니다: {file_path}")

    wb = openpyxl.load_workbook(file_path, data_only=True)
    ws = wb.active

    # 날짜나 제목 정보 추출 (Row 2 등에 날짜가 있는 경우)
    date_info = ""
    for r in range(1, 5):
        val = ws.cell(r, 2).value or ws.cell(r, 1).value or ws.cell(r, 3).value
        if val and any(char.isdigit() for char in str(val)):
            date_info = str(val).strip()
            break

    teachers: Dict[str, Any] = {}
    classes: Dict[str, Any] = {}
    subjects_set = set()

    for r in range(7, ws.max_row + 1):
        t_info = ws.cell(r, 3).value
        if not t_info:
            continue

        raw_str = str(t_info).strip()
        m = TEACHER_PATTERN.match(raw_str)
        if m:
            t_id = m.group(1).strip()
            t_name = m.group(2).strip()
        else:
            t_id = raw_str
            t_name = raw_str

        # 교사 초기화
        t_key = t_id
        teachers[t_key] = {
            'id': t_id,
            'name': t_name,
            'displayName': f"{t_name} ({t_id})",
            'totalLessons': 0,
            'schedule': {d: {str(p): [] for p in range(1, 9)} for d in DAYS}
        }

        # 각 요일/교시 파싱
        for day in DAYS:
            for p_idx, col in enumerate(DAY_COLS[day], start=1):
                val = ws.cell(r, col).value
                if not val:
                    continue

                # 콤마로 여러 과목/반이 기재된 경우 대응
                raw_items = [x.strip() for x in str(val).split(',') if x.strip()]
                for item in raw_items:
                    pm = SUBJECT_PATTERN.match(item)
                    if pm:
                        grade = int(pm.group(1))
                        subject = pm.group(2).strip()
                        c_num = int(pm.group(3))
                        class_key = f"{grade}-{c_num}"
                        subjects_set.add(subject)

                        lesson = {
                            'grade': grade,
                            'classNum': c_num,
                            'classKey': class_key,
                            'subject': subject,
                            'teacherId': t_id,
                            'teacherName': t_name,
                            'day': day,
                            'period': p_idx,
                            'raw': item
                        }

                        teachers[t_key]['schedule'][day][str(p_idx)].append(lesson)
                        teachers[t_key]['totalLessons'] += 1

                        if class_key not in classes:
                            classes[class_key] = {
                                'grade': grade,
                                'classNum': c_num,
                                'classKey': class_key,
                                'displayName': f"{grade}학년 {c_num}반",
                                'schedule': {d: {str(p): [] for p in range(1, 9)} for d in DAYS}
                            }
                        classes[class_key]['schedule'][day][str(p_idx)].append(lesson)

    # 학급 정렬 (학년 오름차순, 반 오름차순)
    sorted_class_keys = sorted(
        classes.keys(),
        key=lambda k: (classes[k]['grade'], classes[k]['classNum'])
    )

    # 교사 정렬 (이름 가나다순)
    sorted_teacher_keys = sorted(
        teachers.keys(),
        key=lambda k: teachers[k]['name']
    )

    grades = sorted(list(set(classes[k]['grade'] for k in classes)))

    return {
        'dateInfo': date_info,
        'days': DAYS,
        'periods': list(range(1, 9)),
        'grades': grades,
        'classList': [classes[k] for k in sorted_class_keys],
        'classKeys': sorted_class_keys,
        'teacherList': [
            {
                'id': teachers[k]['id'],
                'name': teachers[k]['name'],
                'displayName': teachers[k]['displayName'],
                'totalLessons': teachers[k]['totalLessons']
            }
            for k in sorted_teacher_keys
        ],
        'teachers': teachers,
        'classes': classes,
        'subjectList': sorted(list(subjects_set))
    }
