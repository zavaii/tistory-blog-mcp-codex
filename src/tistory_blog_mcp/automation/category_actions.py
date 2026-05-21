"""티스토리 카테고리 조회 자동화."""

import logging
import re
from typing import Any, Optional

from playwright.async_api import Page

from ..config import config
from ..utils.error_handler import handle_playwright_error


logger = logging.getLogger(__name__)


BLOG_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,62}$")


def normalize_blog_name(blog_name: Optional[str]) -> str:
    name = (blog_name or config.TISTORY_BLOG_NAME).strip().strip("/")
    if name.endswith(".tistory.com"):
        name = name.removesuffix(".tistory.com")
    if not BLOG_NAME_PATTERN.fullmatch(name):
        raise ValueError("유효하지 않은 티스토리 블로그 이름입니다.")
    return name


async def get_categories(
    page: Page,
    blog_name: Optional[str] = None,
) -> dict[str, Any]:
    """티스토리 관리 화면에서 카테고리 목록을 추출합니다."""
    try:
        safe_blog_name = normalize_blog_name(blog_name)
        category_url = f"https://{safe_blog_name}.tistory.com/manage/category"
        await page.goto(category_url, wait_until="domcontentloaded", timeout=20000)
        try:
            await page.wait_for_load_state("networkidle", timeout=7000)
        except Exception:
            pass

        if "auth/login" in page.url or "accounts.kakao.com" in page.url:
            return {
                "success": False,
                "message": "티스토리 로그인이 필요합니다.",
                "categories": [],
            }

        raw_categories = await page.evaluate(
            """
            () => {
              const nodes = Array.from(document.querySelectorAll([
                '[data-category-id]',
                '[data-category-no]',
                'a[href*="/category"]',
                'a[href*="category"]',
                '.item_category',
                '.link_category',
                '.txt_category',
                '.name_category',
                'input[name*="category"]'
              ].join(',')));

              return nodes.map((node) => {
                const text = (node.innerText || node.textContent || node.value || '').trim();
                const href = node.href || node.getAttribute('href') || '';
                const id =
                  node.getAttribute('data-category-id') ||
                  node.getAttribute('data-category-no') ||
                  node.getAttribute('value') ||
                  '';
                return { text, href, id };
              });
            }
            """
        )

        categories: list[dict[str, str]] = []
        seen: set[tuple[str, str]] = set()
        excluded_names = {
            "",
            "카테고리",
            "카테고리 관리",
            "분류 전체보기",
            "전체",
            "홈",
            "관리",
        }

        for raw in raw_categories:
            name = str(raw.get("text") or "").strip()
            href = str(raw.get("href") or "").strip()
            category_id = str(raw.get("id") or "").strip()

            if not name or name in excluded_names or len(name) > 80:
                continue
            if name.isdigit():
                continue

            if not category_id:
                id_match = re.search(r"(?:category|categoryId|categoryNo)[=/](\d+)", href)
                if not id_match:
                    id_match = re.search(r"(?:category|categoryId|categoryNo)=(\d+)", href)
                category_id = id_match.group(1) if id_match else ""

            key = (name, category_id)
            if key in seen:
                continue
            seen.add(key)

            categories.append(
                {
                    "name": name,
                    "url": href,
                    "categoryId": category_id,
                    "categoryNo": category_id,
                }
            )

        return {
            "success": True,
            "message": f"{len(categories)}개의 카테고리를 찾았습니다.",
            "categories": categories,
        }
    except Exception as exc:
        custom_error = await handle_playwright_error(exc, page, "get_categories")
        logger.error("카테고리 조회 실패: %s", custom_error, exc_info=True)
        return {
            "success": False,
            "message": f"카테고리 조회 실패: {custom_error}",
            "categories": [],
        }
