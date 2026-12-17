# -*- coding: utf-8 -*-
"""나이스 학생 출결 일괄 자동 입력기 (batch_attendance.py)
사용자 요청 4단계 완벽 구현:
1) 나이스 화면에서 학급담임 > 출결관리 > 출결관리 > 일자 설정 및 조회
2) "마감" 클릭 후 팝업 창에서 질병/미인정/기타/출석인정 선택, 지각/조퇴/결석/결과 선택 후 사유 입력
3) 지각/조퇴/결과의 경우에는 해당하는 교시(1~7) 클릭, 결석의 경우에는 종례 클릭
4) 저장 버튼 클릭 및 확인
"""

from __future__ import annotations
import argparse
import asyncio
import json
import os
import re
import sys
from datetime import datetime, date
from pathlib import Path
from typing import Any, List, Dict, Optional
from playwright.async_api import async_playwright, Page

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import main as M
import teacher_config


async def handle_magam_popup_with_reason(page: Page, gubun: str, jongryu: str, reason: str = ""):
    """출결마감구분 팝업 처리: 구분, 종류(라디오), 사유 텍스트 입력 후 적용 (고속 처리)"""
    await page.wait_for_selector("text=출결마감구분", timeout=5_000)

    # 1. 구분 선택 (질병, 미인정, 기타, 출석인정)
    await page.get_by_text(gubun, exact=True).first.click()

    # 2. 종류 선택 (라디오: 지각, 조퇴, 결석, 결과)
    await page.get_by_role("radio", name=jongryu).click()

    # 3. 사유 텍스트 입력
    if reason:
        try:
            # 팝업 내부의 사유 입력 필드 탐색
            reason_input = page.locator(".cl-dialog-wrapper input[type=text], [role=dialog] input[type=text], .cl-dialog input[type=text]").last
            if await reason_input.count() > 0:
                await reason_input.fill(str(reason).strip())
        except Exception as ex:
            print(f"  ⚠️ 사유 입력 필드 자동 입력 중 참고: {ex}")

    # 4. 적용 버튼 클릭
    apply_btn = page.locator("a").filter(has_text=re.compile(r"^적용$"))
    if await apply_btn.count() > 0:
        await apply_btn.first.click()
    await page.wait_for_timeout(100)


def _parse_date_flexible(s: str) -> date:
    """다양한 날짜 포맷(2026-11-10, 2026.11.10., 20261110 등) 유연하게 파싱"""
    s = str(s).strip()
    m = re.search(r"(\d{4})\D+(\d{1,2})\D+(\d{1,2})", s)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m8 = re.match(r"^(\d{4})(\d{2})(\d{2})$", s)
    if m8:
        return date(int(m8.group(1)), int(m8.group(2)), int(m8.group(3)))
    return datetime.strptime(s, "%Y-%m-%d").date()


async def fast_set_date_and_search(page: Page, target_d: date) -> bool:
    """초고속 날짜 설정 및 조회 (나이스 ExBuilder6 cl-dateinput 완벽 호환 + 화면 날짜 이중 검증)"""
    date_str = target_d.strftime("%Y.%m.%d.")
    date_no_dot = target_d.strftime("%Y.%m.%d")

    # 0. 사이드바 등 열린 오버레이 닫기
    overlay = page.locator(".cl-overlay")
    if await overlay.count() > 0:
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(120)

    # 활성화된 tabpanel 내 날짜 input 검색
    panel = page.locator("[role='tabpanel']:visible").first
    has_panel = await panel.count() > 0
    scope = panel if has_panel else page

    date_input = scope.locator(".cl-dateinput input:visible").first
    if await date_input.count() == 0:
        # fallback: 날짜 포맷 값을 가진 visible input
        inputs = page.locator("input:visible")
        cnt = await inputs.count()
        for i in range(cnt):
            try:
                v = (await inputs.nth(i).input_value()).strip()
                if re.match(r"\d{4}[.\-/]\d{2}[.\-/]\d{2}", v):
                    date_input = inputs.nth(i)
                    break
            except Exception:
                continue

    async def _read_curr_date() -> Optional[date]:
        if await date_input.count() == 0:
            return None
        try:
            v = (await date_input.input_value()).strip()
            m = re.search(r"(\d{4})[.\-/](\d{1,2})[.\-/](\d{1,2})", v)
            if m:
                return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except Exception:
            pass
        return None

    curr_d = await _read_curr_date()
    print(f"  📅 현재 화면 날짜: {curr_d} / 목표 날짜: {target_d}")

    if curr_d != target_d:
        # 전략 1: 날짜 입력칸 오른쪽 (-)/(+) 일수 이동 버튼 활용 (차이 ±1~5일 이내 시 0.05초 만에 모델 값까지 변경)
        if curr_d is not None:
            delta = (target_d - curr_d).days
            if 0 < abs(delta) <= 5:
                btn_sym = "-" if delta < 0 else "+"
                try:
                    clicked_cnt = await page.evaluate(
                        """([sym, times]) => {
                            const inputs = Array.from(document.querySelectorAll('.cl-dateinput input')).filter(el => el.offsetParent !== null);
                            if (inputs.length === 0) return 0;
                            const inp = inputs[0];
                            // 상위 3단계 이내 컨테이너에서 '-' 또는 '+' 버튼 찾기
                            let box = inp.parentElement;
                            for (let k = 0; k < 4 && box; k++) {
                                const btns = Array.from(box.querySelectorAll('a, button, div[role="button"]')).filter(
                                    b => b.offsetParent !== null && b.innerText.trim() === sym
                                );
                                if (btns.length > 0) {
                                    for (let t = 0; t < times; t++) {
                                        btns[0].click();
                                    }
                                    return times;
                                }
                                box = box.parentElement;
                            }
                            return 0;
                        }""",
                        [btn_sym, abs(delta)],
                    )
                    if clicked_cnt > 0:
                        await page.wait_for_timeout(120)
                        curr_d = await _read_curr_date()
                        if curr_d == target_d:
                            print(f"  ⚡ 일수 버튼('{btn_sym}' x{clicked_cnt})으로 초고속 날짜 변경 성공: {date_str}")
                except Exception as ex:
                    print(f"  ℹ️ 일수 버튼 방식 참고: {ex}")

        # 전략 2: 달력 팝업 열어서 이번 달 날짜 정확 클릭 (ExBuilder6 모델 값 공식 업데이트)
        if curr_d != target_d:
            try:
                cal_btn = scope.locator(".cl-dateinput-button:visible").first
                if await cal_btn.count() == 0:
                    cal_btn = page.locator(".cl-dateinput-button:visible").first
                if await cal_btn.count() > 0:
                    await cal_btn.click(timeout=2000)
                    await page.wait_for_timeout(180)

                    # 달력 팝업 헤더 연/월 확인 후 필요 시 월 이동
                    for _ in range(12):
                        cal_ym = await page.evaluate(
                            """() => {
                                const els = Array.from(document.querySelectorAll('.cl-calendar, .cl-popup, [role="dialog"]')).filter(e => e.offsetParent !== null);
                                for (const el of els) {
                                    const m = el.innerText.match(/(\\d{4})\\s*년?\\s*(\\d{1,2})\\s*월/);
                                    if (m) return [parseInt(m[1], 10), parseInt(m[2], 10)];
                                }
                                return null;
                            }"""
                        )
                        if not cal_ym:
                            break
                        cy, cm = cal_ym
                        diff_m = (target_d.year - cy) * 12 + (target_d.month - cm)
                        if diff_m == 0:
                            break
                        # 이전달 / 다음달 버튼 클릭
                        nav_dir = "prev" if diff_m < 0 else "next"
                        moved = await page.evaluate(
                            """(dir) => {
                                const cals = Array.from(document.querySelectorAll('.cl-calendar, .cl-popup, [role="dialog"]')).filter(e => e.offsetParent !== null);
                                if (!cals.length) return false;
                                const cal = cals[cals.length - 1];
                                const btns = Array.from(cal.querySelectorAll('a, button, div[role="button"]')).filter(b => b.offsetParent !== null);
                                if (dir === 'prev') {
                                    const b = btns.find(x => /이전|prev|<|◀|▲/i.test((x.getAttribute('aria-label')||'') + x.className + x.innerText));
                                    if (b) { b.click(); return true; }
                                } else {
                                    const b = btns.find(x => /다음|next|>|▶|▼/i.test((x.getAttribute('aria-label')||'') + x.className + x.innerText));
                                    if (b) { b.click(); return true; }
                                }
                                return false;
                            }""",
                            nav_dir,
                        )
                        if not moved:
                            break
                        await page.wait_for_timeout(100)

                    # 이번 달의 해당 날짜(target_d.day) 클릭: 첫 번째 '1'부터 다음 '1' 전까지만 탐색 (앞/뒤 달 회색 날짜 배제)
                    picked = await page.evaluate(
                        """(targetDay) => {
                            const cals = Array.from(document.querySelectorAll('.cl-calendar, .cl-popup, [role="dialog"]')).filter(e => e.offsetParent !== null);
                            for (let idx = cals.length - 1; idx >= 0; idx--) {
                                const cal = cals[idx];
                                // 달력 내 날짜 셀 후보들 (1~31 숫자만 있는 요소)
                                const allCells = Array.from(cal.querySelectorAll('td, a, button, div, span')).filter(el => {
                                    if (el.offsetParent === null) return false;
                                    // 자식 요소가 없는 말단 텍스트 노드 또는 단일 버튼만
                                    if (el.children.length > 0 && !['TD','A','BUTTON'].includes(el.tagName)) return false;
                                    const t = el.innerText.trim();
                                    return /^\\d{1,2}$/.test(t);
                                });
                                let inCurrentMonth = false;
                                for (const cell of allCells) {
                                    const d = parseInt(cell.innerText.trim(), 10);
                                    if (!inCurrentMonth) {
                                        if (d === 1) inCurrentMonth = true;
                                        else continue;
                                    } else {
                                        if (d === 1) break; // 다음 달 시작 -> 중단
                                    }
                                    if (d === targetDay) {
                                        cell.click();
                                        return true;
                                    }
                                }
                            }
                            return false;
                        }""",
                        target_d.day,
                    )
                    if picked:
                        await page.wait_for_timeout(150)
                        curr_d = await _read_curr_date()
                        if curr_d == target_d:
                            print(f"  ⚡ 달력 팝업 클릭으로 날짜 변경 성공: {date_str}")
                    else:
                        await page.keyboard.press("Escape")
                        await page.wait_for_timeout(80)
            except Exception as ex:
                print(f"  ℹ️ 달력 팝업 방식 참고: {ex}")

        # 전략 3: ExBuilder6 마스킹 인풋 키보드 순차 타이핑 (dot 제외 숫자 8자리)
        if curr_d != target_d and await date_input.count() > 0:
            print(f"  ⌨️ 키보드 순차 입력으로 날짜 설정 시도: {target_d.strftime('%Y%m%d')}")
            await date_input.click(force=True)
            await date_input.press("Control+a")
            await date_input.press("BackSpace")
            await date_input.press_sequentially(target_d.strftime("%Y%m%d"), delay=15)
            await date_input.press("Enter")
            await page.wait_for_timeout(100)
            await date_input.press("Tab")
            await page.wait_for_timeout(120)
            curr_d = await _read_curr_date()

    if curr_d != target_d:
        raise RuntimeError(f"날짜 입력칸을 목표 날짜({date_str})로 변경하지 못했습니다. 현재값: {curr_d}")

    # 알림 팝업 방해 제거
    await M.dismiss_alert_popup(page, timeout=400)

    # 2. 활성화된(보이는) tabpanel 내부의 실제로 보이는 '조회' 버튼 정확 클릭
    search_btn = page.locator("[role='tabpanel']:visible a:visible, [role='tabpanel']:visible button:visible").filter(has_text=re.compile(r"^조회$"))
    if await search_btn.count() == 0:
        search_btn = page.locator("a:visible, button:visible").filter(has_text=re.compile(r"^조회$"))

    if await search_btn.count() > 0:
        clicked = False
        for attempt in range(3):
            try:
                await search_btn.first.click(timeout=3000)
                clicked = True
                print("  ✅ 조회 버튼 클릭 완료")
                break
            except Exception:
                await M.dismiss_alert_popup(page, timeout=600)
                await page.wait_for_timeout(120)
        if not clicked:
            await search_btn.first.click(force=True)
            print("  ✅ 조회 버튼(강제) 클릭 완료")
    else:
        return await M.set_date_and_search(page, target_d)

    # 조회 후 알림 팝업 처리
    await M.dismiss_alert_popup(page, timeout=500)

    # 3. 그리드 상단 요약 헤더(예: '1학년 7반 2026.11.10. Total 26')에 목표 날짜가 반영될 때까지 대기 및 이중 검증!
    try:
        await page.wait_for_function(
            """(expected) => {
                const body = document.body.innerText || '';
                const m = body.match(/\\d+학년\\s*\\d+반\\s*(\\d{4}\\.\\d{2}\\.\\d{2})/);
                if (m) return m[1] === expected;
                return false;
            }""",
            arg=date_no_dot,
            timeout=4500,
        )
        print(f"  ✅ 화면 조회 날짜 검증 완료: {date_str}")
    except Exception:
        # 한 번 더 확인: 그리드 요약 텍스트가 아직 이전 날짜인 경우 조회 재시도
        shown = await page.evaluate(
            """() => {
                const m = (document.body.innerText || '').match(/\\d+학년\\s*\\d+반\\s*(\\d{4}\\.\\d{2}\\.\\d{2})/);
                return m ? m[1] : '';
            }"""
        )
        if shown and shown != date_no_dot:
            print(f"  ⚠️ 조회 화면 날짜({shown})가 목표({date_no_dot})와 달라 재조회를 시도합니다...")
            await search_btn.first.click(force=True)
            await M.dismiss_alert_popup(page, timeout=500)
            await page.wait_for_timeout(800)
            shown2 = await page.evaluate(
                """() => {
                    const m = (document.body.innerText || '').match(/\\d+학년\\s*\\d+반\\s*(\\d{4}\\.\\d{2}\\.\\d{2})/);
                    return m ? m[1] : '';
                }"""
            )
            if shown2 and shown2 != date_no_dot:
                raise RuntimeError(f"안전 중단: 나이스 화면의 조회 일자({shown2})가 요청한 일자({date_no_dot})와 일치하지 않습니다.")

    try:
        await page.wait_for_selector(".cl-grid-row", timeout=2500)
    except Exception:
        await page.wait_for_timeout(300)
    return True


async def pick_student_row_by_number(page: Page, number: str) -> Any:
    """학생 번호(number)만으로 나이스 출결 그리드 행 초고속 특정 (DOM API children 방식, SyntaxError 원천 차단)"""
    num_clean = str(number).strip()
    idx = await page.evaluate(
        """(num) => {
            const rows = document.querySelectorAll('.cl-grid-row');
            for (let i = 0; i < rows.length; i++) {
                const cells = rows[i].children;
                if (cells && cells.length > 1) {
                    const txt = cells[1].innerText.trim();
                    if (txt === num || txt === num + '번') return i;
                }
                const fullTxt = rows[i].innerText.trim();
                const parts = fullTxt.split(/\\s+/);
                if (parts.length > 0 && (parts[0] === num || parts[0] === num + '번')) return i;
            }
            return -1;
        }""",
        num_clean
    )
    if idx >= 0:
        return page.locator(".cl-grid-row").nth(idx)

    raise RuntimeError(f"나이스 출결 화면에서 {num_clean}번 학생 행을 찾을 수 없습니다.")


async def click_magam_cell_by_number(page: Page, number: str, col: int = 2):
    """학생 번호 기반 마감 셀 클릭 (col=2 -> nth-child(4))"""
    row = await pick_student_row_by_number(page, number)
    await row.scroll_into_view_if_needed()
    nth = col + 2
    cell = row.locator(f"> div:nth-child({nth})").locator(".cl-text")
    if await cell.count() == 0:
        cell = row.locator(f"> div:nth-child({nth})")
    await cell.click(timeout=4000)


async def click_period_or_jongrye(page: Page, number: str, jongryu: str, periods: list, day_cols: list):
    """지각/조퇴/결과의 경우 해당 교시 클릭, 결석의 경우 전일 결석이므로 추가 교시 클릭 생략"""
    if jongryu == "결석":
        # 나이스에서 '결석'은 마감 열에 구분/종류를 입력하면 하루 전체 결석으로 처리됩니다.
        # 종례나 특정 교시를 단독 클릭하면 '출결마감구분만 존재하거나 교시만 체크되어 있습니다' 오류가 발생하므로 교시 클릭을 생략합니다.
        print(f"  ✅ {number}번: 결석 마감 적용 완료 (전일 결석 처리)")
        return

    row = await pick_student_row_by_number(page, number)
    await row.scroll_into_view_if_needed()

    # 지각, 조퇴, 결과: 해당 교시 클릭
    if not periods:
        periods = [1] if jongryu == "지각" else [M.day_last_period(day_cols)]

    for p_num in periods:
        try:
            p_int = int(p_num)
        except Exception:
            continue
        col = M.gyosi_col_index(p_int, day_cols)
        if col is not None:
            nth = col + 2
            cell = row.locator(f"> div:nth-child({nth})").locator(".cl-text")
            if await cell.count() == 0:
                cell = row.locator(f"> div:nth-child({nth})")
            await cell.click(timeout=4000)
            await page.wait_for_timeout(80)
            apply_btn = page.locator("a").filter(has_text=re.compile(r"^적용$"))
            if await apply_btn.count() > 0:
                await apply_btn.first.click()
                await page.wait_for_timeout(80)
            print(f"  ✅ {number}번: {jongryu} {p_int}교시 셀 클릭 완료")


async def run_batch_attendance(target_date_str: str, items: list, dry_run: bool = False):
    """출결 일괄 입력 메인 비동기 루틴"""
    try:
        M.load_teacher_settings()
    except Exception as ex:
        print(f"  ℹ️ 교사 설정 로드 참고: {ex}")

    neis_url = getattr(M, "NEIS_URL", None)
    if not neis_url:
        try:
            cfg = teacher_config.load_config()
            neis_url = cfg.get("neis_url", "https://gne.neis.go.kr")
            M.NEIS_URL = neis_url
        except Exception:
            neis_url = "https://gne.neis.go.kr"
            M.NEIS_URL = neis_url

    target_date = _parse_date_flexible(target_date_str)

    print(f"🚀 [나이스 학생 출결 일괄 자동 입력 시작] 일자: {target_date_str}, 대상 인원: {len(items)}명")

    PROFILE_DIR = str(teacher_config.CONFIG_DIR / "chrome_profile")
    os.makedirs(PROFILE_DIR, exist_ok=True)

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=PROFILE_DIR,
            channel="chrome",
            headless=False,
            args=[
                "--profile-directory=Default",
                "--disable-blink-features=AutomationControlled",
                "--disable-features=PrivateNetworkAccessForNavigations,PrivateNetworkAccessPermissionPrompt,PermissionChip",
                "--disable-web-security",
                "--allow-running-insecure-content",
                "--test-type",
                "--start-maximized",
                "--noerrdialogs",
            ],
            ignore_default_args=["--enable-automation", "--no-sandbox"],
            viewport=None,
        )
        if neis_url:
            try:
                await context.grant_permissions(["notifications"], origin=M._origin_of(neis_url))
            except Exception:
                pass
        page = context.pages[0] if context.pages else await context.new_page()
        await page.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")

        try:
            print(f"🌐 나이스 페이지 이동 중: {neis_url}")
            await page.goto(neis_url, wait_until="commit", timeout=35_000)
            await page.wait_for_timeout(300)

            print("🔐 나이스 로그인 처리 중 (자동 로그인 또는 수동 로그인 대기)...")
            await M.auto_login(page)
            await page.wait_for_timeout(300)

            print("🏫 학급담임 > 출결관리 > 출결관리 페이지 진입 중...")
            await M.wait_for_attendance_page(page)

            print(f"📅 일자 설정 및 조회: {target_date_str}")
            ok = await fast_set_date_and_search(page, target_date)
            if not ok:
                raise RuntimeError(f"{target_date_str} 일자 조회에 실패했습니다.")

            day_cols = await M.read_day_columns(page)
            print(f"📋 나이스 일일 출결 열 파싱 완료: {len(day_cols)}개 열 감지")

            # 각 학생별 순차 입력
            for idx, item in enumerate(items, 1):
                num = str(item.get("number", item.get("num", ""))).strip()
                gubun = str(item.get("gubun", "질병")).strip()  # 질병, 미인정, 기타, 출석인정
                jongryu = str(item.get("jongryu", "결석")).strip()  # 지각, 조퇴, 결석, 결과
                reason = str(item.get("reason", "")).strip()
                periods = item.get("periods", [])

                print(f"\n▶️ [{idx}/{len(items)}] 학생 {num}번 처리: {gubun} {jongryu} (사유: {reason})")

                # 1단계: 번호 기준 마감 셀 클릭 (col=2)
                await click_magam_cell_by_number(page, num, col=2)

                # 2단계: 팝업 창에서 구분, 종류, 사유 입력 후 적용
                await handle_magam_popup_with_reason(page, gubun, jongryu, reason)

                # 3단계: 지각/조퇴/결과는 해당 교시, 결석은 전일 결석 처리
                await click_period_or_jongrye(page, num, jongryu, periods, day_cols)

            if dry_run:
                print("\n⚠️ 모의 실행(Dry Run) 모드이므로 저장은 수행하지 않고 종료합니다.")
                await page.wait_for_timeout(1000)
                return True

            # 4단계: 저장
            print("\n💾 [저장] 나이스 출결 저장 버튼 클릭 중...")
            save_status, save_msg = await M.save_page(page)
            print(f"🎉 저장 완료 결과: {save_status} - {save_msg}")
            await page.wait_for_timeout(800)
            return True

        except Exception as ex:
            print(f"❌ 나이스 출결 일괄 입력 중 오류 발생: {ex}")
            import traceback
            traceback.print_exc()
            print("⚠️ 오류 확인을 위해 브라우저 창을 8초간 열어둔 뒤 정리합니다...")
            try:
                await page.wait_for_timeout(8000)
            except Exception:
                pass
            return False
        finally:
            try:
                await context.close()
            except Exception:
                pass


def main():
    parser = argparse.ArgumentParser(description="나이스 학생 출결 일괄 자동 입력기")
    parser.add_argument("--date", required=True, help="입력 대상 일자 (YYYY-MM-DD)")
    parser.add_argument("--data", required=True, help="입력 데이터 JSON 파일 경로 또는 JSON 문자열")
    parser.add_argument("--dry-run", action="store_true", help="저장 없이 폼 채우기만 확인")
    args = parser.parse_args()

    items = []
    if os.path.exists(args.data):
        with open(args.data, "r", encoding="utf-8") as f:
            items = json.load(f)
    else:
        items = json.loads(args.data)

    success = asyncio.run(run_batch_attendance(args.date, items, dry_run=args.dry_run))
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
