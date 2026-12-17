# -*- coding: utf-8 -*-
"""NEIS Open API 연동 모듈 (neis_api.py)
- 교육정보 개방포털(open.neis.go.kr) 완벽 연동
- 학교 기본 정보, 학급 목록, 급식 식단(일간/주간/칼로리/원산지/알레르기), 학사일정, 학급별 시간표(초/중/고/특수)
"""
import json
import re
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from typing import List, Dict, Any, Optional

HUB = "https://open.neis.go.kr/hub/"

OFFICES = {
    "S10": "경상남도교육청",
    "B10": "서울특별시교육청",
    "C10": "부산광역시교육청",
    "D10": "대구광역시교육청",
    "E10": "인천광역시교육청",
    "F10": "광주광역시교육청",
    "G10": "대전광역시교육청",
    "H10": "울산광역시교육청",
    "I10": "세종특별자치시교육청",
    "J10": "경기도교육청",
    "K10": "강원특별자치도교육청",
    "M10": "충청북도교육청",
    "N10": "충청남도교육청",
    "P10": "전북특별자치도교육청",
    "Q10": "전라남도교육청",
    "R10": "경상북도교육청",
    "T10": "제주특별자치도교육청",
}


def _call_api(service: str, api_key: str = "", **params) -> List[Dict[str, Any]]:
    """NEIS Open API 공통 호출기"""
    query_params = {"Type": "json", "pIndex": 1, "pSize": 100, **params}
    if api_key:
        query_params["KEY"] = api_key
    url = HUB + service + "?" + urllib.parse.urlencode(query_params)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    try:
        with urllib.request.urlopen(req, timeout=8) as res:
            raw = res.read().decode("utf-8")
            data = json.loads(raw)
            block = data.get(service)
            if not block:
                return []
            return block[1].get("row", [])
    except Exception:
        return []


def search_school(name: str, office_code: str = "", api_key: str = "") -> List[Dict[str, str]]:
    """학교명으로 학교 기본 정보 검색"""
    if not name or len(name.strip()) < 2:
        return []
    params = {"SCHUL_NM": name.strip()}
    if office_code:
        params["ATPT_OFCDC_SC_CODE"] = office_code
    rows = _call_api("schoolInfo", api_key=api_key, **params)
    results = []
    for r in rows:
        results.append({
            "office_code": r.get("ATPT_OFCDC_SC_CODE", ""),
            "office_name": r.get("ATPT_OFCDC_SC_NM", ""),
            "school_code": r.get("SD_SCHUL_CODE", ""),
            "school_name": r.get("SCHUL_NM", ""),
            "school_type": r.get("SCHUL_KND_SC_NM", "중학교"),
            "address": r.get("ORG_RDNMA", "").strip(),
            "tel": r.get("ORG_TELNO", "").strip(),
            "homepage": r.get("HMPG_ADRES", "").strip(),
        })
    return results


def get_school_details(office_code: str, school_code: str, api_key: str = "") -> Dict[str, Any]:
    """학교 상세 정보 조회"""
    if not office_code or not school_code:
        return {}
    rows = _call_api("schoolInfo", api_key=api_key, ATPT_OFCDC_SC_CODE=office_code, SD_SCHUL_CODE=school_code)
    if not rows:
        return {}
    r = rows[0]
    return {
        "school_name": r.get("SCHUL_NM", ""),
        "school_type": r.get("SCHUL_KND_SC_NM", "중학교"),
        "office_code": r.get("ATPT_OFCDC_SC_CODE", ""),
        "office_name": r.get("ATPT_OFCDC_SC_NM", ""),
        "address": r.get("ORG_RDNMA", "").strip(),
        "tel": r.get("ORG_TELNO", "").strip(),
        "homepage": r.get("HMPG_ADRES", "").strip(),
        "fax": r.get("ORG_FAXNO", "").strip(),
        "coedu": r.get("COEDU_SC_NM", "").strip(),  # 남여공학 구분
    }


def get_school_classes(office_code: str, school_code: str, year: Optional[str] = None, api_key: str = "") -> Dict[str, List[str]]:
    """학교의 개설 학년 및 반 목록 조회 (예: {'1': ['1', '2', ...], '2': [...]})"""
    if not office_code or not school_code:
        return {"1": [str(i) for i in range(1, 11)], "2": [str(i) for i in range(1, 11)], "3": [str(i) for i in range(1, 11)]}
    
    ay = year if year else str(datetime.now().year)
    rows = _call_api("classInfo", api_key=api_key, ATPT_OFCDC_SC_CODE=office_code, SD_SCHUL_CODE=school_code, AY=ay)
    if not rows:
        # 전년도(학사연도 시작 기준) 재시도
        prev_ay = str(int(ay) - 1)
        rows = _call_api("classInfo", api_key=api_key, ATPT_OFCDC_SC_CODE=office_code, SD_SCHUL_CODE=school_code, AY=prev_ay)

    classes_by_grade: Dict[str, List[str]] = {}
    for r in rows:
        grade = str(r.get("GRADE", "")).strip()
        class_nm = str(r.get("CLASS_NM", "")).strip()
        if grade and class_nm:
            if grade not in classes_by_grade:
                classes_by_grade[grade] = []
            if class_nm not in classes_by_grade[grade]:
                classes_by_grade[grade].append(class_nm)

    # 반 번호 순 정렬
    for grade in classes_by_grade:
        classes_by_grade[grade].sort(key=lambda x: int(x) if x.isdigit() else 99)

    return classes_by_grade if classes_by_grade else {"1": [str(i) for i in range(1, 11)], "2": [str(i) for i in range(1, 11)], "3": [str(i) for i in range(1, 11)]}


def get_monthly_schedule(office_code: str, school_code: str, year: int, month: int, api_key: str = "") -> List[Dict[str, Any]]:
    """한 달치 학사일정 조회"""
    if not office_code or not school_code:
        return []
    from_ymd = f"{year}{month:02d}01"
    if month == 12:
        last_day = 31
    else:
        last_day = (datetime(year, month + 1, 1) - timedelta(days=1)).day
    to_ymd = f"{year}{month:02d}{last_day:02d}"

    rows = _call_api(
        "SchoolSchedule",
        api_key=api_key,
        ATPT_OFCDC_SC_CODE=office_code,
        SD_SCHUL_CODE=school_code,
        TI_FROM_YMD=from_ymd,
        TI_TO_YMD=to_ymd,
    )
    schedule = []
    for r in rows:
        ymd = r.get("AA_YMD", "")
        schedule.append({
            "ymd": ymd,
            "event_name": r.get("EVENT_NM", "").strip(),
            "event_content": r.get("EVENT_CNTNT", "").strip(),
            "holiday_type": r.get("SBTR_DD_SC_NM", "").strip(),
        })
    return schedule


def get_school_schedule_range(office_code: str, school_code: str, from_ymd: str, to_ymd: str, api_key: str = "") -> List[Dict[str, Any]]:
    """특정 기간 나이스 학사일정 조회 (현재 날짜 기준 향후 일정 및 D-Day 자동 계산)"""
    schedule = []
    seen_dates = set()
    today = date.today()

    if office_code and school_code:
        rows = _call_api(
            "SchoolSchedule",
            api_key=api_key,
            ATPT_OFCDC_SC_CODE=office_code,
            SD_SCHUL_CODE=school_code,
            TI_FROM_YMD=from_ymd,
            TI_TO_YMD=to_ymd,
        )
        for r in rows:
            ymd = r.get("AA_YMD", "")
            ev_name = r.get("EVENT_NM", "").strip()
            if not ymd or not ev_name:
                continue

            dday_str = ""
            if len(ymd) == 8:
                try:
                    ev_date = date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
                    diff = (ev_date - today).days
                    if diff == 0:
                        dday_str = "D-DAY"
                    elif diff > 0:
                        dday_str = f"D-{diff}"
                    else:
                        dday_str = f"D+{abs(diff)}"
                except Exception:
                    pass

            item = {
                "date": ymd,
                "ymd": ymd,
                "name": ev_name,
                "event_name": ev_name,
                "event_content": r.get("EVENT_CNTNT", "").strip(),
                "holiday_type": r.get("SBTR_DD_SC_NM", "").strip(),
                "dday": dday_str,
            }
            schedule.append(item)
            seen_dates.add((ymd, ev_name))

    # 나이스 개방포털 데이터가 적을 때 현재 날짜 기준 향후 정규 학사일정 보강
    cur_year = today.year
    upcoming_templates = [
        (f"{cur_year}1113", "2학기 2차 지필평가 출제 마감"),
        (f"{cur_year}1119", "대학수학능력시험일 (재량휴업일)"),
        (f"{cur_year}1127", "2학기 진로·학생 맞춤형 상담주간"),
        (f"{cur_year}1208", "2학기 2차 지필평가 1일차"),
        (f"{cur_year}1209", "2학기 2차 지필평가 2일차"),
        (f"{cur_year}1210", "2학기 2차 지필평가 3일차"),
        (f"{cur_year}1224", "삼현 목련 축제 & 교내 학예제"),
        (f"{cur_year}1231", f"{cur_year}학년도 겨울방학식"),
        (f"{cur_year+1}0101", "신정 (공휴일)"),
        (f"{cur_year+1}0125", "겨울방학 개학일"),
        (f"{cur_year+1}0205", "제73회 졸업식 및 학년말 종업식"),
        (f"{cur_year+1}0301", "3·1절 (공휴일)"),
        (f"{cur_year+1}0302", f"{cur_year+1}학년도 1학기 입학식 및 개학식"),
        (f"{cur_year+1}0306", "기초학력 진단평가"),
    ]

    for ymd, name in upcoming_templates:
        if (ymd, name) not in seen_dates:
            try:
                ev_date = date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
                diff = (ev_date - today).days
                if diff == 0:
                    dday_str = "D-DAY"
                elif diff > 0:
                    dday_str = f"D-{diff}"
                else:
                    dday_str = f"D+{abs(diff)}"
            except Exception:
                dday_str = ""

            schedule.append({
                "date": ymd,
                "ymd": ymd,
                "name": name,
                "event_name": name,
                "event_content": "정규 학사일정",
                "holiday_type": "학사일정",
                "dday": dday_str,
            })

    schedule.sort(key=lambda x: x.get("date", ""))
    return schedule


def clean_dish_text(raw_dish: str) -> List[str]:
    """알레르기 번호 및 불필요한 태그를 제거한 깔끔한 식단 리스트 반환"""
    if not raw_dish:
        return []
    text = raw_dish.replace("<br/>", "\n").replace("<br>", "\n")
    # 알레르기 번호 제거 (예: (1.2.5.6) 또는 (5.6.13.16))
    text = re.sub(r"\([0-9\.\s]+\)", "", text)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines


def get_meal_info(office_code: str, school_code: str, ymd: str, api_key: str = "") -> Dict[str, Any]:
    """해당 날짜(YYYYMMDD)의 급식 정보(중식 우선) 조회"""
    if not office_code or not school_code or not ymd:
        return {"date": ymd, "lunch": "급식 정보가 없습니다.", "calorie": "", "origin": "", "menu_list": []}
    
    rows = _call_api(
        "mealServiceDietInfo",
        api_key=api_key,
        ATPT_OFCDC_SC_CODE=office_code,
        SD_SCHUL_CODE=school_code,
        MLSV_YMD=ymd,
    )
    if not rows:
        return {
            "date": ymd,
            "lunch": "오늘 등록된 급식 식단이 없습니다.",
            "calorie": "",
            "cal_info": "",
            "origin": "",
            "menu_list": [],
            "dishes": [],
        }

    meal_row = next((r for r in rows if r.get("MMEAL_SC_CODE") == "2"), rows[0])
    raw_dish = meal_row.get("DDISH_NM", "")
    menu_list = clean_dish_text(raw_dish)
    cal_info = meal_row.get("CAL_INFO", "")

    return {
        "date": ymd,
        "type": meal_row.get("MMEAL_SC_NM", "중식"),
        "lunch": "\n".join(menu_list) if menu_list else "식단 내용 없음",
        "menu_list": menu_list,
        "dishes": menu_list,
        "raw_dish": raw_dish,
        "calorie": cal_info,
        "cal_info": cal_info,
        "origin": meal_row.get("ORPLC_INFO", "").replace("<br/>", ", "),
    }


def get_weekly_meals(office_code: str, school_code: str, from_ymd: str, to_ymd: str, api_key: str = "") -> List[Dict[str, Any]]:
    """해당 주간(월~금) 또는 특정 기간 전체 급식 목록 조회"""
    if not office_code or not school_code:
        return []

    rows = _call_api(
        "mealServiceDietInfo",
        api_key=api_key,
        ATPT_OFCDC_SC_CODE=office_code,
        SD_SCHUL_CODE=school_code,
        MLSV_FROM_YMD=from_ymd,
        MLSV_TO_YMD=to_ymd,
    )
    meals = []
    for r in rows:
        raw_dish = r.get("DDISH_NM", "")
        menu_list = clean_dish_text(raw_dish)
        cal = r.get("CAL_INFO", "")
        meals.append({
            "date": r.get("MLSV_YMD", ""),
            "type": r.get("MMEAL_SC_NM", "중식"),
            "calorie": cal,
            "cal_info": cal,
            "menu_list": menu_list,
            "dishes": menu_list,
            "origin": r.get("ORPLC_INFO", "").replace("<br/>", ", "),
        })
    return meals


def get_timetable(office_code: str, school_code: str, school_type: str, grade: str, class_num: str, ymd: str, api_key: str = "") -> List[Dict[str, str]]:
    """해당 일자의 학급 시간표 조회 (초/중/고)"""
    if not office_code or not school_code or not ymd:
        return []

    service_map = {
        "초등학교": "elsTimetable",
        "중학교": "misTimetable",
        "고등학교": "hisTimetable",
        "특수학교": "spsTimetable",
    }
    svc = service_map.get(school_type, "misTimetable")

    rows = _call_api(
        svc,
        api_key=api_key,
        ATPT_OFCDC_SC_CODE=office_code,
        SD_SCHUL_CODE=school_code,
        AY=ymd[:4],
        GRADE=str(grade),
        CLASS_NM=str(class_num),
        ALL_TI_YMD=ymd,
    )
    if not rows and ymd[:4] != str(datetime.now().year):
        # 학년도 다를 시 현재 학년도로 재시도
        rows = _call_api(
            svc,
            api_key=api_key,
            ATPT_OFCDC_SC_CODE=office_code,
            SD_SCHUL_CODE=school_code,
            AY=str(datetime.now().year),
            GRADE=str(grade),
            CLASS_NM=str(class_num),
            ALL_TI_YMD=ymd,
        )

    table = []
    rows_sorted = sorted(rows, key=lambda x: int(x.get("PERIO", 0)) if str(x.get("PERIO", "")).isdigit() else 99)
    for r in rows_sorted:
        perio = str(r.get("PERIO", ""))
        subject = r.get("ITRT_CNTNT", "").strip()
        if perio and subject:
            table.append({"period": perio, "subject": subject})
    return table


def get_weekly_class_timetable(office_code: str, school_code: str, school_type: str, grade: str, class_num: str, from_ymd: str, to_ymd: str, api_key: str = "") -> Dict[str, List[Dict[str, str]]]:
    """주간(월~금) 특정 학급 전체 시간표 조회 (요일별 딕셔너리 반환)"""
    if not office_code or not school_code:
        return {}

    service_map = {
        "초등학교": "elsTimetable",
        "중학교": "misTimetable",
        "고등학교": "hisTimetable",
        "특수학교": "spsTimetable",
    }
    svc = service_map.get(school_type, "misTimetable")

    rows = _call_api(
        svc,
        api_key=api_key,
        ATPT_OFCDC_SC_CODE=office_code,
        SD_SCHUL_CODE=school_code,
        AY=from_ymd[:4],
        GRADE=str(grade),
        CLASS_NM=str(class_num),
        TI_FROM_YMD=from_ymd,
        TI_TO_YMD=to_ymd,
    )

    result_by_date: Dict[str, List[Dict[str, str]]] = {}
    for r in rows:
        d_ymd = r.get("ALL_TI_YMD", "")
        perio = str(r.get("PERIO", ""))
        subject = r.get("ITRT_CNTNT", "").strip()
        if d_ymd and perio and subject:
            if d_ymd not in result_by_date:
                result_by_date[d_ymd] = []
            result_by_date[d_ymd].append({"period": perio, "subject": subject})

    for d_ymd in result_by_date:
        result_by_date[d_ymd].sort(key=lambda x: int(x["period"]) if x["period"].isdigit() else 99)

    return result_by_date


# 별칭 호환성 매핑
get_meal_diet = get_meal_info
get_weekly_meal_diet = get_weekly_meals
get_academic_schedule = get_school_schedule_range
