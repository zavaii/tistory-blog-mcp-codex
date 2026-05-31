"""티스토리 글쓰기 자동화."""

import asyncio
import logging
import re
from typing import Any, Optional
from urllib.parse import urljoin

from playwright.async_api import Frame, Locator, Page, TimeoutError as PlaywrightTimeout

from .image_upload import upload_images
from .selectors import (
    POST_WRITE_CATEGORY_SELECT,
    POST_WRITE_COMPLETE_BTN,
    POST_WRITE_CONTENT_BODY,
    POST_WRITE_CONTENT_FRAME,
    POST_WRITE_DRAFT_BTN,
    POST_WRITE_FINAL_PUBLISH_BTN,
    POST_WRITE_TAG_INPUT,
    POST_WRITE_TITLE,
)
from ..config import BLOG_NAME_PATTERN, config, normalize_tistory_blog_name
from ..utils.exceptions import ElementNotFoundError, PostError


logger = logging.getLogger(__name__)

class TistoryBlogPostError(PostError):
    """티스토리 글쓰기 관련 에러."""


async def _action_pause(multiplier: float = 1.0) -> None:
    delay = max(config.ACTION_DELAY_SECONDS * multiplier, 0)
    if delay:
        await asyncio.sleep(delay)


def _as_list(selectors: str | list[str]) -> list[str]:
    return selectors if isinstance(selectors, list) else [selectors]


def normalize_blog_name(blog_name: Optional[str]) -> str:
    name = normalize_tistory_blog_name(blog_name or config.TISTORY_BLOG_NAME)
    if not BLOG_NAME_PATTERN.fullmatch(name):
        raise TistoryBlogPostError("유효하지 않은 티스토리 블로그 이름입니다.")
    return name


async def _first_locator(
    page: Page,
    selectors: str | list[str],
    *,
    include_frames: bool = True,
    frames_first: bool = False,
) -> tuple[Locator, str] | None:
    contexts: list[Page | Frame] = [page, *page.frames] if include_frames else [page]
    if frames_first:
        contexts = [*page.frames, page]

    for context in contexts:
        for selector in _as_list(selectors):
            try:
                locator = context.locator(selector).first
                if await locator.count() > 0 and await locator.is_visible():
                    return locator, selector
            except Exception as exc:
                logger.debug("Locator lookup failed (%s): %s", selector, exc)
    return None


async def _click_first(
    page: Page,
    selectors: str | list[str],
    *,
    include_frames: bool = True,
    timeout: int = 5000,
) -> str | None:
    contexts: list[Page | Frame] = [page, *page.frames] if include_frames else [page]
    for context in contexts:
        for selector in _as_list(selectors):
            try:
                locator_group = context.locator(selector)
                count = await locator_group.count()
                for index in range(min(count, 10)):
                    locator = locator_group.nth(index)
                    if not await locator.is_visible():
                        continue
                    await locator.click(timeout=timeout)
                    await _action_pause()
                    logger.info("Clicked selector: %s", selector)
                    return selector
            except Exception as exc:
                logger.debug("Selector click failed (%s): %s", selector, exc)
    return None


async def _click_first_in_dialog(
    page: Page,
    selectors: str | list[str],
    *,
    timeout: int = 5000,
) -> str | None:
    dialog_selectors = [
        "[role='dialog']",
        ".modal",
        ".layer",
        ".popup",
        ".wrap_layer",
        ".layer_popup",
    ]
    for dialog_selector in dialog_selectors:
        for selector in _as_list(selectors):
            try:
                locator_group = page.locator(f"{dialog_selector} {selector}")
                count = await locator_group.count()
                for index in range(min(count, 10)):
                    locator = locator_group.nth(index)
                    if not await locator.is_visible():
                        continue
                    await locator.click(timeout=timeout)
                    await _action_pause()
                    logger.info("Clicked dialog selector: %s", selector)
                    return selector
            except Exception as exc:
                logger.debug("Dialog selector click failed (%s): %s", selector, exc)
    return None


async def _replace_text(page: Page, locator: Locator, value: str) -> None:
    try:
        await locator.fill(value, timeout=5000)
        await _action_pause()
        return
    except Exception:
        pass

    try:
        await locator.evaluate(
            """
            (node, value) => {
              if ('value' in node) {
                node.value = value;
              } else {
                node.textContent = value;
              }
              node.dispatchEvent(new InputEvent('input', {
                bubbles: true,
                inputType: 'insertText',
                data: value
              }));
              node.dispatchEvent(new Event('change', { bubbles: true }));
            }
            """,
            value,
        )
        await _action_pause()
        return
    except Exception:
        pass

    await locator.click(timeout=5000)
    await _action_pause()
    await page.keyboard.press("ControlOrMeta+A")
    await page.keyboard.insert_text(value)
    await _action_pause()


async def _close_editor_popups(page: Page) -> None:
    close_selectors = [
        "button:has-text('확인')",
        "button:has-text('닫기')",
        "button:has-text('취소')",
        ".btn_close",
        ".ico_close",
    ]
    for selector in close_selectors:
        try:
            locator = page.locator(selector).first
            if await locator.count() > 0:
                await locator.click(timeout=1500)
                await _action_pause(0.5)
        except Exception:
            continue


async def _body_text(page: Page) -> str:
    try:
        return await page.locator("body").inner_text(timeout=1500)
    except Exception:
        return ""


def _first_marker(text: str, markers: list[str]) -> str | None:
    return next((marker for marker in markers if marker in text), None)


def _looks_like_html(content: str) -> bool:
    html_tags = r"!doctype|html|head|body|main|article|section|h[1-6]|p|ul|ol|table|div"
    return bool(re.search(rf"<\s*(?:{html_tags})\b", content, re.I))


async def _set_tinymce_html_content(page: Page, content: str) -> bool:
    try:
        result = await page.evaluate(
            """
            (value) => {
              if (!window.tinymce) {
                return { success: false, reason: 'tinymce missing' };
              }

              const editor = window.tinymce.activeEditor
                || window.tinymce.editors.find((item) => item && !item.removed);
              if (!editor || !editor.initialized) {
                return { success: false, reason: 'editor missing' };
              }

              const parsed = new DOMParser().parseFromString(value, 'text/html');
              const html = parsed.body ? parsed.body.innerHTML.trim() : value;
              editor.setContent(html || value, { format: 'html' });
              editor.fire('input');
              editor.fire('change');
              editor.save();

              return {
                success: true,
                text: editor.getContent({ format: 'text' }).trim().slice(0, 200)
              };
            }
            """,
            content,
        )
    except Exception as exc:
        logger.debug("TinyMCE HTML 입력 실패: %s", exc)
        return False

    if result.get("success") and result.get("text"):
        logger.info("TinyMCE HTML 본문 입력 완료")
        return True

    logger.debug("TinyMCE HTML 입력 결과가 비어 있습니다: %s", result)
    return False


async def _wait_for_action_result(
    page: Page,
    *,
    action_name: str,
    success_markers: list[str],
    timeout_ms: int = 15000,
) -> str | None:
    before_url = page.url
    deadline = asyncio.get_running_loop().time() + timeout_ms / 1000
    error_markers = [
        "제목을 입력",
        "내용을 입력",
        "로그인이 필요",
        "권한이 없",
        "실패",
        "오류",
        "다시 시도",
    ]

    while asyncio.get_running_loop().time() < deadline:
        try:
            await page.wait_for_load_state("networkidle", timeout=1000)
        except PlaywrightTimeout:
            pass

        text = await _body_text(page)
        error_marker = _first_marker(text, error_markers)
        if error_marker:
            raise TistoryBlogPostError(
                f"{action_name} 실패로 보이는 메시지가 표시되었습니다: {error_marker}"
            )

        success_marker = _first_marker(text, success_markers)
        if success_marker:
            logger.info("%s 성공 메시지 확인: %s", action_name, success_marker)
            return page.url

        if page.url != before_url and "/manage/newpost" not in page.url:
            logger.info("%s 후 URL 변경 확인: %s", action_name, page.url)
            return page.url

        await asyncio.sleep(0.5)

    raise TistoryBlogPostError(f"{action_name} 완료 여부를 확인할 수 없습니다.")


async def _find_public_post_url(
    page: Page,
    *,
    title: str,
    blog_name: Optional[str] = None,
) -> str | None:
    """발행 후 편집 화면에 남는 경우 블로그 첫 화면에서 공개 글 URL을 찾습니다."""
    safe_blog_name = normalize_blog_name(blog_name)
    blog_url = f"https://{safe_blog_name}.tistory.com/"

    try:
        await page.goto(blog_url, wait_until="domcontentloaded", timeout=15000)
        try:
            await page.wait_for_load_state("networkidle", timeout=5000)
        except PlaywrightTimeout:
            pass

        links = await page.locator("a").evaluate_all(
            """
            (nodes, title) => nodes
              .map((node) => ({
                href: node.getAttribute('href') || '',
                text: (node.textContent || '').trim(),
                label: node.getAttribute('data-tiara-name')
                  || node.getAttribute('data-tiara-copy')
                  || ''
              }))
              .filter((item) => item.href && (item.text.includes(title) || item.label === title))
            """,
            title,
        )
    except Exception as exc:
        logger.debug("Published post URL lookup failed: %s", exc)
        return None

    for item in links:
        href = item.get("href", "")
        if href and not href.startswith("#"):
            return urljoin(blog_url, href)

    return None


async def _wait_for_editor_ready(page: Page, timeout_ms: int = 20000) -> None:
    deadline = asyncio.get_running_loop().time() + timeout_ms / 1000
    while asyncio.get_running_loop().time() < deadline:
        if await _first_locator(page, POST_WRITE_TITLE):
            return
        if await _first_locator(page, POST_WRITE_CONTENT_BODY, frames_first=True):
            return
        await asyncio.sleep(0.5)

    raise TistoryBlogPostError("티스토리 글쓰기 에디터를 찾을 수 없습니다.")


async def navigate_to_post_write_page(
    page: Page,
    blog_name: Optional[str] = None,
    timeout: int = 30000,
) -> None:
    """티스토리 글쓰기 페이지로 이동합니다."""
    safe_blog_name = normalize_blog_name(blog_name)
    write_urls = [
        f"https://{safe_blog_name}.tistory.com/manage/newpost",
        f"https://{safe_blog_name}.tistory.com/manage/post",
    ]

    last_error: Exception | None = None
    for url in write_urls:
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            try:
                await page.wait_for_load_state("networkidle", timeout=7000)
            except PlaywrightTimeout:
                pass

            if "auth/login" in page.url or "accounts.kakao.com" in page.url:
                raise TistoryBlogPostError("티스토리 로그인이 필요합니다.")

            await _close_editor_popups(page)
            await _wait_for_editor_ready(page)
            logger.info("티스토리 글쓰기 페이지로 이동: %s", page.url)
            return
        except Exception as exc:
            last_error = exc
            logger.debug("글쓰기 URL 실패 (%s): %s", url, exc)

    raise TistoryBlogPostError(f"글쓰기 페이지 이동 실패: {last_error}")


async def fill_post_title(page: Page, title: str) -> None:
    found = await _first_locator(page, POST_WRITE_TITLE)
    if not found:
        raise ElementNotFoundError(
            "Title input not found",
            details={"selectors": POST_WRITE_TITLE},
        )

    locator, selector = found
    await _replace_text(page, locator, title)
    logger.info("제목 입력 완료: %s (%s)", title, selector)


async def fill_post_content(page: Page, content: str) -> None:
    found = await _first_locator(page, POST_WRITE_CONTENT_BODY, frames_first=True)
    if not found:
        # 일부 티스토리 에디터는 iframe이 늦게 생성되므로 iframe 로딩을 한 번 더 기다립니다.
        for iframe_selector in _as_list(POST_WRITE_CONTENT_FRAME):
            try:
                await page.wait_for_selector(iframe_selector, timeout=3000)
                found = await _first_locator(
                    page,
                    POST_WRITE_CONTENT_BODY,
                    frames_first=True,
                )
                if found:
                    break
            except Exception:
                continue

    if not found:
        raise ElementNotFoundError(
            "Content editor not found",
            details={"selectors": POST_WRITE_CONTENT_BODY},
        )

    locator, selector = found
    if _looks_like_html(content):
        if await _set_tinymce_html_content(page, content):
            return

        try:
            await locator.evaluate(
                """
                (node, value) => {
                  const parsed = new DOMParser().parseFromString(value, 'text/html');
                  const bodyHtml = parsed.body ? parsed.body.innerHTML.trim() : '';
                  const html = bodyHtml || value;

                  if ('value' in node && !node.isContentEditable) {
                    node.value = html;
                  } else {
                    node.innerHTML = html;
                  }

                  node.dispatchEvent(new InputEvent('input', {
                    bubbles: true,
                    inputType: 'insertHTML',
                    data: html
                  }));
                  node.dispatchEvent(new Event('change', { bubbles: true }));
                }
                """,
                content,
            )
            logger.info("HTML 본문 입력 완료 (%s)", selector)
            return
        except Exception as exc:
            logger.debug("HTML 본문 입력 실패, 텍스트 입력으로 재시도 (%s): %s", selector, exc)

    await _replace_text(page, locator, content)
    logger.info("본문 입력 완료 (%s)", selector)


async def select_category(page: Page, category: Optional[str]) -> None:
    if not category:
        return

    found = await _first_locator(page, POST_WRITE_CATEGORY_SELECT)
    if not found:
        raise ElementNotFoundError(
            "Category selector not found",
            details={"selectors": POST_WRITE_CATEGORY_SELECT},
        )

    locator, selector = found
    try:
        await locator.select_option(value=category)
        logger.info("카테고리 선택 완료(value): %s", category)
        return
    except Exception:
        pass

    try:
        await locator.select_option(label=category)
        logger.info("카테고리 선택 완료(label): %s", category)
        return
    except Exception:
        pass

    await locator.click(timeout=3000)
    await _action_pause()
    option = page.get_by_text(category, exact=True).first
    if await option.count() > 0:
        await option.click(timeout=3000)
        await _action_pause()
        logger.info("카테고리 선택 완료(text): %s", category)
        return

    raise TistoryBlogPostError(f"카테고리를 선택할 수 없습니다: {category} ({selector})")


async def fill_tags(page: Page, tags: Optional[list[str]]) -> None:
    if not tags:
        return

    clean_tags = [tag.strip().lstrip("#") for tag in tags if tag and tag.strip()]
    if not clean_tags:
        return

    found = await _first_locator(page, POST_WRITE_TAG_INPUT)
    if not found:
        logger.warning("태그 입력란을 찾지 못해 태그 입력을 건너뜁니다.")
        return

    locator, selector = found
    await _replace_text(page, locator, ", ".join(clean_tags))
    try:
        await locator.press("Enter", timeout=1000)
    except Exception:
        pass
    logger.info("태그 입력 완료 (%s): %s", selector, clean_tags)


async def save_draft(page: Page) -> dict[str, Any]:
    clicked = await _click_first(page, POST_WRITE_DRAFT_BTN)
    if not clicked:
        raise TistoryBlogPostError("임시저장 버튼을 찾을 수 없습니다.")

    await _wait_for_action_result(
        page,
        action_name="임시저장",
        success_markers=["임시저장되었습니다", "저장되었습니다", "저장 완료", "저장됨"],
    )

    return {
        "success": True,
        "message": "글을 임시저장했습니다.",
        "post_url": None,
    }


async def select_public_publish_option(page: Page) -> None:
    """발행 레이어에서 공개 발행 옵션을 선택합니다."""
    public_option = page.locator("input#open20").first
    if await public_option.count() == 0:
        raise TistoryBlogPostError("공개 발행 옵션을 찾을 수 없습니다.")

    try:
        await public_option.check(timeout=5000, force=True)
    except Exception:
        await public_option.click(timeout=5000, force=True)
    await _action_pause()

    await _action_pause(0.5)

    try:
        checked = await public_option.is_checked(timeout=1000)
    except Exception:
        checked = False

    if not checked:
        raise TistoryBlogPostError("공개 발행 옵션을 선택할 수 없습니다.")


async def publish_post(
    page: Page,
    *,
    title: str,
    blog_name: Optional[str] = None,
) -> dict[str, Any]:
    clicked = await _click_first(page, POST_WRITE_COMPLETE_BTN)
    if not clicked:
        raise TistoryBlogPostError("완료/발행 버튼을 찾을 수 없습니다.")

    await _action_pause()
    await select_public_publish_option(page)

    # 발행 설정 레이어가 열리는 경우 최종 발행 버튼을 한 번 더 누릅니다.
    final_clicked = await _click_first_in_dialog(page, POST_WRITE_FINAL_PUBLISH_BTN)
    if not final_clicked:
        final_clicked = await _click_first(page, POST_WRITE_FINAL_PUBLISH_BTN)
    if not final_clicked:
        raise TistoryBlogPostError("최종 발행 버튼을 찾을 수 없습니다.")

    try:
        post_url = await _wait_for_action_result(
            page,
            action_name="발행",
            success_markers=[
                "발행되었습니다",
                "게시되었습니다",
                "공개 발행되었습니다",
                "발행 완료",
            ],
        )
    except TistoryBlogPostError:
        post_url = await _find_public_post_url(
            page,
            title=title,
            blog_name=blog_name,
        )
        if not post_url:
            raise

    return {
        "success": True,
        "message": "발행 요청을 완료했습니다.",
        "post_url": post_url,
    }


async def create_blog_post(
    page: Page,
    title: str,
    content: str,
    blog_name: Optional[str] = None,
    category: Optional[str] = None,
    tags: Optional[list[str]] = None,
    publish: bool = False,
    images: Optional[list[str]] = None,
) -> dict[str, Any]:
    """티스토리 글을 작성하고 발행 또는 임시저장합니다."""
    await navigate_to_post_write_page(page, blog_name=blog_name)
    await fill_post_title(page, title)
    await _action_pause()
    await fill_post_content(page, content)
    await _action_pause()
    await select_category(page, category)
    await _action_pause()
    await fill_tags(page, tags)
    await _action_pause()

    image_results = []
    if images:
        image_results = await upload_images(page, images)
        await _action_pause()

    result = (
        await publish_post(page, title=title, blog_name=blog_name)
        if publish
        else await save_draft(page)
    )
    result.update(
        {
            "title": title,
            "images_uploaded": len(
                [item for item in image_results if item.get("success")]
            ),
        }
    )
    return result
