"""티스토리 MCP Tool 정의와 핸들러."""

import logging
from typing import Any, Optional, TypedDict

from playwright.async_api import Page

from ..automation.category_actions import get_categories
from ..automation.post_actions import create_blog_post, TistoryBlogPostError
from ..utils.error_handler import handle_playwright_error
from ..utils.exceptions import TistoryBlogError, UploadError
from ..utils.retry import retry_on_error


logger = logging.getLogger(__name__)


class ToolMetadata(TypedDict):
    name: str
    description: str
    inputSchema: dict[str, Any]


POST_PROPERTIES: dict[str, dict[str, Any]] = {
    "blog_name": {
        "type": "string",
        "description": "티스토리 블로그 이름. sample.tistory.com이면 sample. 미지정 시 TISTORY_BLOG_NAME 사용",
    },
    "title": {
        "type": "string",
        "description": "글 제목",
    },
    "content": {
        "type": "string",
        "description": "글 본문 내용",
    },
    "category": {
        "type": "string",
        "description": "카테고리 이름 또는 ID (선택)",
    },
    "tags": {
        "type": "array",
        "items": {"type": "string"},
        "description": "태그 목록 (선택)",
    },
    "images": {
        "type": "array",
        "items": {"type": "string"},
        "description": "첨부할 이미지 파일 경로 또는 data:image/... Base64 목록 (선택)",
    },
}


TOOLS_METADATA: dict[str, ToolMetadata] = {
    "tistory_blog_create_post": {
        "name": "tistory_blog_create_post",
        "description": "티스토리 블로그에 새 글을 작성합니다. publish=true면 발행, 기본값은 임시저장입니다.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **POST_PROPERTIES,
                "publish": {
                    "type": "boolean",
                    "description": "즉시 발행 여부. 기본 false",
                    "default": False,
                },
            },
            "required": ["title", "content"],
        },
    },
    "tistory_blog_save_draft": {
        "name": "tistory_blog_save_draft",
        "description": "티스토리 블로그 글쓰기 화면에 새 글을 입력하고 임시저장합니다.",
        "inputSchema": {
            "type": "object",
            "properties": POST_PROPERTIES,
            "required": ["title", "content"],
        },
    },
    "tistory_blog_list_categories": {
        "name": "tistory_blog_list_categories",
        "description": "티스토리 블로그의 카테고리 목록을 가져옵니다.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "blog_name": {
                    "type": "string",
                    "description": "티스토리 블로그 이름. 미지정 시 TISTORY_BLOG_NAME 사용",
                },
            },
            "required": [],
        },
    },
}


def get_tools_list() -> list[ToolMetadata]:
    return list(TOOLS_METADATA.values())


@retry_on_error
async def handle_create_post(
    page: Page,
    title: str,
    content: str,
    blog_name: Optional[str] = None,
    category: Optional[str] = None,
    tags: Optional[list[str]] = None,
    images: Optional[list[str]] = None,
    publish: bool = False,
) -> dict[str, Any]:
    """티스토리에 글을 작성합니다."""
    try:
        logger.info("티스토리 글 작성 시작: %s", title)
        return await create_blog_post(
            page=page,
            title=title,
            content=content,
            blog_name=blog_name,
            category=category,
            tags=tags,
            publish=publish,
            images=images,
        )
    except UploadError as exc:
        logger.error("이미지 업로드 실패: %s", exc)
        return {
            "success": False,
            "message": f"이미지 업로드 실패: {exc}",
            "post_url": None,
            "title": title,
            "images_uploaded": 0,
        }
    except TistoryBlogPostError as exc:
        logger.error("글 작성 실패: %s", exc)
        return {
            "success": False,
            "message": f"글 작성 중 오류가 발생했습니다: {exc}",
            "post_url": None,
            "title": title,
            "images_uploaded": 0,
        }
    except Exception as exc:
        custom_error = await handle_playwright_error(exc, page, "create_post")
        logger.error("예상치 못한 오류: %s", custom_error, exc_info=True)
        if isinstance(custom_error, TistoryBlogError):
            raise custom_error
        return {
            "success": False,
            "message": f"예상치 못한 오류: {custom_error}",
            "post_url": None,
            "title": title,
            "images_uploaded": 0,
        }


async def handle_save_draft(
    page: Page,
    title: str,
    content: str,
    blog_name: Optional[str] = None,
    category: Optional[str] = None,
    tags: Optional[list[str]] = None,
    images: Optional[list[str]] = None,
) -> dict[str, Any]:
    result = await handle_create_post(
        page=page,
        title=title,
        content=content,
        blog_name=blog_name,
        category=category,
        tags=tags,
        images=images,
        publish=False,
    )
    return result


async def handle_list_categories(
    page: Page,
    blog_name: Optional[str] = None,
) -> dict[str, Any]:
    logger.info("티스토리 카테고리 목록 조회 시작")
    return await get_categories(page, blog_name=blog_name)
