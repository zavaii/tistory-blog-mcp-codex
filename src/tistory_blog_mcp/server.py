"""티스토리 블로그 MCP 서버."""

import asyncio
import json
import logging
from typing import Any, Optional

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool
from playwright.async_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    async_playwright,
)

from .config import config, get_browser_config
from .mcp.tools import (
    TOOLS_METADATA,
    handle_create_post,
    handle_list_categories,
    handle_save_draft,
)
from .services.session_manager import SessionManager
from .utils.trace_manager import trace_manager


logging.basicConfig(level=config.LOG_LEVEL)
logger = logging.getLogger(__name__)
logger.setLevel(config.LOG_LEVEL)


class TistoryBlogMCPServer:
    """티스토리 블로그 MCP 서버."""

    def __init__(self) -> None:
        self.server = Server("tistory-blog")
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.session_manager: Optional[SessionManager] = None
        self._initialize_lock = asyncio.Lock()

        self._register_tools()

    def _register_tools(self) -> None:
        @self.server.call_tool()  # type: ignore[misc]
        async def call_tool(name: str, arguments: dict[str, Any]) -> list[dict[str, str]]:
            arguments = arguments or {}
            logger.info("Tool called: %s with keys: %s", name, sorted(arguments.keys()))

            try:
                if name not in TOOLS_METADATA:
                    return [{"type": "text", "text": f"알 수 없는 Tool: {name}"}]

                page = await self.get_page()

                if self.context and config.SAVE_DEBUG_ARTIFACTS:
                    await trace_manager.start_trace(self.context, name=name)

                if name == "tistory_blog_create_post":
                    result = await handle_create_post(
                        page=page,
                        title=arguments["title"],
                        content=arguments["content"],
                        blog_name=arguments.get("blog_name"),
                        category=arguments.get("category"),
                        tags=arguments.get("tags"),
                        images=arguments.get("images"),
                        publish=arguments.get("publish", False),
                    )
                elif name == "tistory_blog_save_draft":
                    result = await handle_save_draft(
                        page=page,
                        title=arguments["title"],
                        content=arguments["content"],
                        blog_name=arguments.get("blog_name"),
                        category=arguments.get("category"),
                        tags=arguments.get("tags"),
                        images=arguments.get("images"),
                    )
                elif name == "tistory_blog_list_categories":
                    result = await handle_list_categories(
                        page=page,
                        blog_name=arguments.get("blog_name"),
                    )
                else:
                    result = {"success": False, "message": f"지원하지 않는 Tool: {name}"}

                if self.context and config.SAVE_DEBUG_ARTIFACTS:
                    await trace_manager.stop_trace(self.context, success=True)

                return [
                    {
                        "type": "text",
                        "text": json.dumps(result, ensure_ascii=False, indent=2),
                    }
                ]
            except Exception as exc:
                logger.error("Tool execution error: %s", exc, exc_info=True)

                if self.context and config.SAVE_DEBUG_ARTIFACTS:
                    await trace_manager.stop_trace(self.context, success=False)

                return [{"type": "text", "text": f"오류 발생: {exc}"}]

        @self.server.list_tools()  # type: ignore[misc,no-untyped-call]
        async def list_tools() -> list[Tool]:
            return [
                Tool(
                    name=tool_data["name"],
                    description=tool_data["description"],
                    inputSchema=tool_data["inputSchema"],
                )
                for tool_data in TOOLS_METADATA.values()
            ]

        logger.info("Registered %s tools", len(TOOLS_METADATA))

    async def initialize(self) -> None:
        """브라우저 및 세션 초기화.

        Codex가 서버 시작 시 도구 목록을 먼저 조회할 수 있도록 실제 브라우저와
        로그인 초기화는 첫 도구 호출 시점까지 지연합니다.
        """
        async with self._initialize_lock:
            if self.context:
                return

            logger.info("Initializing Tistory Blog MCP Server...")
            try:
                config.validate()
                self.session_manager = SessionManager(
                    blog_name=config.TISTORY_BLOG_NAME,
                    user_id=config.TISTORY_LOGIN_ID,
                    password=config.TISTORY_LOGIN_PASSWORD,
                    storage_path=config.SESSION_STORAGE_PATH,
                    session_validity_hours=config.SESSION_VALIDITY_HOURS,
                    manual_login_timeout_seconds=config.MANUAL_LOGIN_TIMEOUT_SECONDS,
                )

                playwright = await async_playwright().start()
                self.playwright = playwright
                browser_config = get_browser_config()
                self.browser = await playwright.chromium.launch(**browser_config)
                logger.info(
                    "Browser launched (headless=%s)",
                    browser_config.get("headless", True),
                )

                self.context = await self.session_manager.get_or_create_session(
                    self.browser,
                    headless=config.HEADLESS,
                )
                logger.info("Browser context initialized")
            except Exception:
                await self.cleanup()
                raise

    async def cleanup(self) -> None:
        logger.info("Cleaning up resources...")

        if self.context:
            await self.context.close()
            self.context = None

        if self.browser:
            await self.browser.close()
            self.browser = None

        if self.playwright:
            await self.playwright.stop()
            self.playwright = None

        self.session_manager = None

    async def get_page(self) -> Page:
        if not self.context:
            await self.initialize()

        if not self.context:
            raise RuntimeError("Browser context initialization failed.")

        pages = self.context.pages
        return pages[0] if pages else await self.context.new_page()

    async def run(self) -> None:
        try:
            async with stdio_server() as (read_stream, write_stream):
                logger.info("MCP Server started successfully")
                await self.server.run(
                    read_stream,
                    write_stream,
                    self.server.create_initialization_options(),
                )
        finally:
            await self.cleanup()


async def async_main() -> None:
    server = TistoryBlogMCPServer()
    await server.run()


def main() -> None:
    asyncio.run(async_main())


if __name__ == "__main__":
    main()
