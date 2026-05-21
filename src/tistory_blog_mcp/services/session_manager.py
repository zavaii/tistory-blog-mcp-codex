"""티스토리 세션 관리자."""

from datetime import datetime, timedelta
from pathlib import Path

from playwright.async_api import Browser, BrowserContext

from ..automation.login import login_to_tistory, verify_login_session
from ..config import get_context_config


class SessionManager:
    """Playwright storage state 기반 티스토리 세션 관리자."""

    def __init__(
        self,
        blog_name: str,
        user_id: str = "",
        password: str = "",
        storage_path: str = "playwright-state/tistory-auth.json",
        session_validity_hours: int = 72,
        manual_login_timeout_seconds: int = 180,
    ):
        self.blog_name = blog_name
        self.user_id = user_id
        self.password = password
        self.storage_path = storage_path
        self.session_validity_hours = session_validity_hours
        self.manual_login_timeout_seconds = manual_login_timeout_seconds
        self.last_login_time: datetime | None = None

    def is_session_file_valid(self) -> bool:
        path = Path(self.storage_path)
        if not path.exists():
            return False

        file_mtime = datetime.fromtimestamp(path.stat().st_mtime)
        return datetime.now() - file_mtime <= timedelta(
            hours=self.session_validity_hours
        )

    async def is_session_valid(self, context: BrowserContext) -> bool:
        if not self.is_session_file_valid():
            return False

        page = await context.new_page()
        try:
            return await verify_login_session(page, self.blog_name)
        finally:
            await page.close()

    async def get_or_create_session(
        self,
        browser: Browser,
        headless: bool = True,
    ) -> BrowserContext:
        context_config = get_context_config()

        if self.is_session_file_valid():
            try:
                context = await browser.new_context(
                    storage_state=self.storage_path,
                    **context_config,
                )
                if await self.is_session_valid(context):
                    print(f"저장된 티스토리 세션 재사용: {self.storage_path}")
                    return context

                print("저장된 티스토리 세션이 만료되었습니다. 다시 로그인합니다.")
                await context.close()
            except Exception as exc:
                print(f"티스토리 세션 복원 실패: {exc}. 다시 로그인합니다.")

        context = await browser.new_context(**context_config)
        page = await context.new_page()
        try:
            result = await login_to_tistory(
                page=page,
                blog_name=self.blog_name,
                user_id=self.user_id,
                password=self.password,
                storage_state_path=self.storage_path,
                headless=headless,
                manual_login_timeout_seconds=self.manual_login_timeout_seconds,
            )
            self.last_login_time = datetime.now()
            print(result["message"])
            print(f"   세션 저장: {result['storage_state_path']}")
            return context
        except Exception:
            await context.close()
            raise
        finally:
            await page.close()

    async def refresh_session_if_needed(
        self,
        browser: Browser,
        context: BrowserContext,
        headless: bool = True,
    ) -> BrowserContext:
        if await self.is_session_valid(context):
            return context

        print("티스토리 세션이 만료되었습니다. 다시 로그인합니다.")
        await context.close()
        return await self.get_or_create_session(browser, headless)

    def clear_session(self) -> None:
        path = Path(self.storage_path)
        if path.exists():
            path.unlink()
            print(f"티스토리 세션 파일 삭제: {self.storage_path}")
