# -*- coding: utf-8 -*-
"""학생 명렬표 및 생활기록부 관리 모듈 (student_manager.py)
- 학생 명렬표 CSV 파싱 (UTF-8, CP949 지원)
- 학생별 누적 관찰 메모 및 특기사항 기록 관리
- 나이스 양식 호환 CSV/엑셀 내보내기
"""
import csv
import json
import os
import shutil
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple

APP_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "edufine-dashboard"
STUDENTS_FILE = APP_DIR / "students.json"
TEMPLATE_SRC = Path(__file__).resolve().parent.parent / "templates" / "학생명렬표_기본양식.csv"


def get_default_template_path() -> Path:
    return TEMPLATE_SRC


def export_sample_template(target_path: str) -> bool:
    """기본 학생 명렬표 CSV 양식을 사용자가 지정한 위치로 복사/다운로드"""
    try:
        if TEMPLATE_SRC.exists():
            shutil.copyfile(str(TEMPLATE_SRC), target_path)
            return True
        else:
            # 템플릿이 없을 경우 생성
            with open(target_path, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["학년", "반", "번호", "이름", "성별", "역할및특징", "관찰메모"])
                writer.writerow(["1", "1", "1", "김민준", "남", "학급회장", "수업 태도가 바르고 모둠 활동을 주도함."])
                writer.writerow(["1", "1", "2", "이서연", "여", "부회장", "자기주도적 학습 역량과 탐구심이 뛰어남."])
            return True
    except Exception:
        return False


def load_students_data() -> List[Dict[str, Any]]:
    """저장된 학생 목록 및 메모 로드"""
    if not STUDENTS_FILE.exists():
        return []
    try:
        return json.loads(STUDENTS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_students_data(students: List[Dict[str, Any]]) -> bool:
    """학생 목록 및 메모 저장"""
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        STUDENTS_FILE.write_text(json.dumps(students, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except Exception:
        return False


def parse_csv_roster(file_path: str) -> Tuple[bool, List[Dict[str, Any]], str]:
    """업로드된 CSV 명렬표 파일 파싱 (utf-8-sig, utf-8, cp949 인코딩 순차 시도)"""
    encodings = ["utf-8-sig", "utf-8", "cp949", "euc-kr"]
    rows = []
    success = False
    used_enc = ""

    for enc in encodings:
        try:
            with open(file_path, "r", encoding=enc) as f:
                reader = csv.reader(f)
                rows = list(reader)
                if rows:
                    success = True
                    used_enc = enc
                    break
        except Exception:
            continue

    if not success or not rows:
        return False, [], "CSV 파일을 읽을 수 없거나 내용이 비어 있습니다."

    header = [h.strip() for h in rows[0]]
    # 컬럼 인덱스 찾기
    col_grade = next((i for i, h in enumerate(header) if "학년" in h), -1)
    col_class = next((i for i, h in enumerate(header) if "반" in h), -1)
    col_num = next((i for i, h in enumerate(header) if "번호" in h or "학번" in h), -1)
    col_name = next((i for i, h in enumerate(header) if "이름" in h or "성명" in h), -1)
    col_gender = next((i for i, h in enumerate(header) if "성별" in h), -1)
    col_role = next((i for i, h in enumerate(header) if "역할" in h or "특징" in h or "직책" in h), -1)
    col_memo = next((i for i, h in enumerate(header) if "메모" in h or "관찰" in h or "특기" in h), -1)

    if col_name == -1:
        return False, [], "'이름' 또는 '성명' 열을 찾을 수 없습니다. 양식을 확인해 주세요."

    # 기존 저장된 메모나 생성결과 보존을 위한 맵핑
    existing_students = {s.get("id"): s for s in load_students_data()}

    parsed_students = []
    for r_idx, row in enumerate(rows[1:], start=2):
        if not row or not any(row):
            continue
        
        name = row[col_name].strip() if col_name < len(row) else ""
        if not name:
            continue

        grade = row[col_grade].strip() if col_grade != -1 and col_grade < len(row) else "1"
        class_num = row[col_class].strip() if col_class != -1 and col_class < len(row) else "1"
        num = row[col_num].strip() if col_num != -1 and col_num < len(row) else str(r_idx - 1)
        gender = row[col_gender].strip() if col_gender != -1 and col_gender < len(row) else ""
        role = row[col_role].strip() if col_role != -1 and col_role < len(row) else "학생"
        memo = row[col_memo].strip() if col_memo != -1 and col_memo < len(row) else ""

        # 고유 ID 생성 (예: 1-1-01-김민준)
        try:
            num_int = int(re.sub(r'[^0-9]', '', num))
            num_fmt = f"{num_int:02d}"
        except Exception:
            num_fmt = num
        
        sid = f"{grade}-{class_num}-{num_fmt}-{name}"
        
        # 기존 데이터가 있으면 유지/병합
        old_item = existing_students.get(sid, {})
        student_obj = {
            "id": sid,
            "grade": grade,
            "class_num": class_num,
            "num": num_fmt,
            "name": name,
            "gender": gender,
            "role": role,
            "memos": old_item.get("memos", memo if memo else ""),
            "generated_records": old_item.get("generated_records", {}),
        }
        parsed_students.append(student_obj)

    if not parsed_students:
        return False, [], "유효한 학생 데이터가 없습니다."

    # 저장
    save_students_data(parsed_students)
    return True, parsed_students, f"총 {len(parsed_students)}명의 학생 명렬표를 성공적으로 불러왔습니다."


def export_records_to_csv(students: List[Dict[str, Any]], category: str, target_path: str) -> bool:
    """나이스 등록용 CSV 내보내기 (학년, 반, 번호, 성명, 과세특/행발 내용)"""
    try:
        with open(target_path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["학년", "반", "번호", "성명", "항목", "생성내용", "글자수", "바이트"])
            for s in students:
                records = s.get("generated_records", {})
                rec_info = records.get(category, {})
                text = rec_info.get("text", "") if isinstance(rec_info, dict) else str(rec_info)
                b_info = rec_info.get("bytes", 0) if isinstance(rec_info, dict) else len(text.encode("utf-8"))
                c_info = rec_info.get("chars", 0) if isinstance(rec_info, dict) else len(text)
                
                writer.writerow([
                    s.get("grade", "1"),
                    s.get("class_num", "1"),
                    s.get("num", "1"),
                    s.get("name", ""),
                    category,
                    text,
                    c_info,
                    b_info
                ])
        return True
    except Exception:
        return False
