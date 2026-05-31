"""티스토리/카카오 로그인 자동화."""

import asyncio
import logging
import time
from pathlib import Path
from typing import Optional

from playwright.async_api import Page, TimeoutError as PlaywrightTimeout

from .selectors import LOGIN_BTN, LOGIN_ID_INPUT, LOGIN_KAKAO_BUTTON, LOGIN_PW_INPUT
from ..config import config
from ..utils.exceptions import LoginError, InvalidCredentialsError


logger = logging.getLogger(__name__)


class TistoryLoginError(LoginError):
    """티스토리 로그인 관련 에러."""


def _as_list(selectors: str | list[str]) -> list[str]:
    return selectors if isinstance(selectors, list) else [selectors]


def _is_login_url(url: str) -> bool:
    lowered = url.lower()
    return (
        "auth/login" in lowered
        or "accounts.kakao.com" in lowered
        or "login" in lowered and "tistory.com" in lowered
    )


async def _click_first(page: Page, selectors: str | list[str], timeout: int = 3000) -> bool:
    for selector in _as_list(selectors):
        try:
            locator = page.locator(selector).first
            await locator.wait_for(state="visible", timeout=timeout)
            await locator.click(timeout=timeout)
            await asyncio.sleep(config.ACTION_DELAY_SECONDS)
            logger.info("Clicked selector: %s", selector)
            return True
        except Exception as exc:
            logger.debug("Selector click failed (%s): %s", selector, exc)
    return False


async def _fill_first(
    page: Page,
    selectors: str | list[str],
    value: str,
    timeout: int = 3000,
) -> bool:
    for selector in _as_list(selectors):
        try:
            locator = page.locator(selector).first
            await locator.wait_for(state="visible", timeout=timeout)
            await locator.fill(value, timeout=timeout)
            await asyncio.sleep(config.ACTION_DELAY_SECONDS)
            logger.info("Filled selector: %s", selector)
            return True
        except Exception as exc:
            logger.debug("Selector fill failed (%s): %s", selector, exc)
    return False


async def _has_tistory_cookie(page: Page) -> bool:
    cookies = await page.context.cookies()
    return any("tistory.com" in cookie.get("domain", "") for cookie in cookies)


async def _body_has_login_marker(page: Page) -> bool:
    try:
        body_text = (await page.locator("body").inner_text(timeout=1500)).strip()
    except Exception:
        return False

    login_markers = ["카카오계정 로그인", "로그인 후 이용", "로그인하세요"]
    return any(marker in body_text for marker in login_markers)


async def _current_page_has_authenticated_signal(page: Page) -> bool:
    if _is_login_url(page.url):
        return False
    if not await _has_tistory_cookie(page):
        return False
    return not await _body_has_login_marker(page)


async def verify_login_session(page: Page, blog_name: str) -> bool:
    """저장된 세션이 티스토리 관리 화면에 접근 가능한지 확인합니다."""
    try:
        manage_url = f"https://{blog_name}.tistory.com/manage"
        await page.goto(manage_url, wait_until="domcontentloaded", timeout=15000)
        try:
            await page.wait_for_load_state("networkidle", timeout=5000)
        except PlaywrightTimeout:
            pass

        current_url = page.url
        if _is_login_url(current_url):
            return False

        return await _current_page_has_authenticated_signal(page)
    except Exception as exc:
        logger.debug("Session verification failed: %s", exc)
        return False


async def _wait_for_login(
    page: Page,
    blog_name: str,
    timeout_seconds: int,
    storage_state_path: str,
) -> dict[str, str | bool]:
    deadline = time.monotonic() + timeout_seconds
    last_url = page.url

    while time.monotonic() < deadline:
        # 로그인 화면을 폴링 중일 때는 사용자가 입력 중인 인증 페이지를 건드리지 않습니다.
        # 인증 완료 신호가 보일 때만 관리 페이지 접근으로 최종 검증합니다.
        if await _current_page_has_authenticated_signal(page) and await verify_login_session(
            page,
            blog_name,
        ):
            Path(storage_state_path).parent.mkdir(parents=True, exist_ok=True)
            await page.context.storage_state(path=storage_state_path)
            return {
                "success": True,
                "message": "로그인 세션을 저장했습니다.",
                "storage_state_path": storage_state_path,
            }

        if page.url != last_url:
            last_url = page.url
            logger.info("Waiting for login, current URL: %s", last_url)

        await asyncio.sleep(3)

    raise TistoryLoginError(
        f"로그인 대기 시간이 초과되었습니다. 제한: {timeout_seconds}초"
    )


async def login_to_tistory(
    page: Page,
    blog_name: str,
    user_id: str = "",
    password: str = "",
    storage_state_path: Optional[str] = None,
    headless: bool = True,
    manual_login_timeout_seconds: int = 180,
) -> dict[str, str | bool]:
    """티스토리에 로그인하고 Playwright storage state를 저장합니다.

    저장 세션이 없고 자동 로그인 셀렉터가 막히면 `HEADLESS=false`에서 사용자가
    브라우저로 직접 로그인하도록 대기합니다.
    """
    storage_state_path = storage_state_path or "playwright-state/tistory-auth.json"

    manage_url = f"https://{blog_name}.tistory.com/manage"
    await page.goto(manage_url, wait_until="domcontentloaded", timeout=15000)
    if await verify_login_session(page, blog_name):
        Path(storage_state_path).parent.mkdir(parents=True, exist_ok=True)
        await page.context.storage_state(path=storage_state_path)
        return {
            "success": True,
            "message": "기존 브라우저 세션이 유효합니다.",
            "storage_state_path": storage_state_path,
        }

    await page.goto("https://www.tistory.com/auth/login", wait_until="domcontentloaded")

    attempted_auto_login = False
    if user_id and password:
        attempted_auto_login = True
        await _click_first(page, LOGIN_KAKAO_BUTTON)
        try:
            await page.wait_for_load_state("domcontentloaded", timeout=8000)
        except PlaywrightTimeout:
            pass

        id_filled = await _fill_first(page, LOGIN_ID_INPUT, user_id)
        pw_filled = await _fill_first(page, LOGIN_PW_INPUT, password)
        if id_filled and pw_filled:
            await _click_first(page, LOGIN_BTN)
            try:
                await page.wait_for_load_state("networkidle", timeout=10000)
            except PlaywrightTimeout:
                pass

            if await verify_login_session(page, blog_name):
                Path(storage_state_path).parent.mkdir(parents=True, exist_ok=True)
                await page.context.storage_state(path=storage_state_path)
                return {
                    "success": True,
                    "message": "자동 로그인에 성공했습니다.",
                    "storage_state_path": storage_state_path,
                }

            body_text = ""
            try:
                body_text = await page.locator("body").inner_text(timeout=3000)
            except Exception:
                pass
            if "비밀번호" in body_text and "확인" in body_text:
                raise InvalidCredentialsError("로그인 정보 확인이 필요합니다.")

    if headless:
        suffix = " 자동 로그인도 실패했습니다." if attempted_auto_login else ""
        raise TistoryLoginError(
            "저장된 티스토리 세션이 없고 헤드리스 모드에서는 수동 로그인이 "
            f"불가능합니다.{suffix} HEADLESS=false로 실행해 최초 로그인 세션을 "
            "저장하세요."
        )

    logger.info("수동 로그인을 기다립니다. 브라우저에서 카카오/티스토리 로그인을 완료하세요.")
    return await _wait_for_login(
        page=page,
        blog_name=blog_name,
        timeout_seconds=manual_login_timeout_seconds,
        storage_state_path=storage_state_path,
    )


async def logout_from_tistory(page: Page) -> None:
    """티스토리 로그아웃 페이지로 이동합니다."""
    await page.goto("https://www.tistory.com/auth/logout", wait_until="domcontentloaded")
