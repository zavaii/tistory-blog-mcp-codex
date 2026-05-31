"""티스토리 글쓰기 에디터 이미지 업로드 자동화."""

import asyncio
import base64
import logging
import tempfile
from pathlib import Path
from typing import Any, Optional

from playwright.async_api import Frame, Page, TimeoutError as PlaywrightTimeoutError

from .selectors import (
    POST_WRITE_CONTENT_BODY,
    POST_WRITE_FILE_INPUT,
    POST_WRITE_IMAGE_ATTACH_BTN,
    POST_WRITE_IMAGE_MENU_ITEM,
    POST_WRITE_IMAGE_UPLOAD_BTN,
    POST_WRITE_UPLOADED_IMAGE,
)
from ..config import config, get_allowed_image_dirs
from ..utils.exceptions import ElementNotFoundError, TimeoutError, UploadError
from ..utils.retry import retry_on_error


logger = logging.getLogger(__name__)


SUPPORTED_IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".bmp",
    ".webp",
    ".heic",
    ".heif",
}


def _as_list(selectors: str | list[str]) -> list[str]:
    return selectors if isinstance(selectors, list) else [selectors]


async def _action_pause(multiplier: float = 1.0) -> None:
    delay = max(config.ACTION_DELAY_SECONDS * multiplier, 0)
    if delay:
        await asyncio.sleep(delay)


def validate_image_path_allowed(image_path: Path) -> Path:
    """이미지 경로가 업로드 허용 디렉터리 안에 있는지 검증합니다."""
    resolved_path = image_path.expanduser().resolve()
    allowed_dirs = get_allowed_image_dirs()

    for allowed_dir in allowed_dirs:
        try:
            resolved_path.relative_to(allowed_dir)
            return resolved_path
        except ValueError:
            continue

    allowed_text = ", ".join(str(path) for path in allowed_dirs)
    raise UploadError(
        "Image path is outside allowed upload directories",
        details={"path": str(resolved_path), "allowed_dirs": allowed_text},
    )


def _validate_image_file(
    image_path: str | Path,
    allow_unrestricted_path: bool = False,
) -> Path:
    path = Path(image_path)
    resolved_path = (
        path.expanduser().resolve()
        if allow_unrestricted_path
        else validate_image_path_allowed(path)
    )

    if not resolved_path.exists():
        raise UploadError(
            f"Image file not found: {resolved_path}",
            details={"path": str(resolved_path)},
        )

    file_size = resolved_path.stat().st_size
    if file_size > 10 * 1024 * 1024:
        raise UploadError(
            f"Image file too large: {file_size / 1024 / 1024:.2f}MB (max 10MB)",
            details={"path": str(resolved_path), "size": file_size},
        )

    if resolved_path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
        raise UploadError(
            f"Unsupported image format: {resolved_path.suffix}",
            details={"path": str(resolved_path), "format": resolved_path.suffix},
        )

    return resolved_path


async def _editor_contexts(page: Page) -> list[Page | Frame]:
    contexts: list[Page | Frame] = [page, *page.frames]
    editor_contexts: list[Page | Frame] = []

    for context in contexts:
        for selector in _as_list(POST_WRITE_CONTENT_BODY):
            try:
                locator = context.locator(selector).first
                if await locator.count() > 0 and await locator.is_visible():
                    editor_contexts.append(context)
                    break
            except Exception:
                continue

    return editor_contexts or contexts


async def _upload_control_contexts(page: Page) -> list[Page | Frame]:
    contexts: list[Page | Frame] = [page]
    for context in [*(await _editor_contexts(page)), *page.frames]:
        if context not in contexts:
            contexts.append(context)
    return contexts


async def _image_sources(page: Page) -> set[str]:
    sources: set[str] = set()
    for context in await _editor_contexts(page):
        for selector in _as_list(POST_WRITE_UPLOADED_IMAGE):
            try:
                locator_group = context.locator(selector)
                count = await locator_group.count()
                for index in range(count):
                    locator = locator_group.nth(index)
                    if not await locator.is_visible():
                        continue
                    src = await locator.evaluate(
                        "(node) => node.currentSrc || node.src || node.getAttribute('src') || ''"
                    )
                    if src:
                        sources.add(str(src))
            except Exception:
                continue
    return sources


async def _set_file_input_directly(page: Page, image_path: Path) -> bool:
    contexts: list[Page | Frame] = [page, *page.frames]
    for context in contexts:
        for selector in _as_list(POST_WRITE_FILE_INPUT):
            try:
                locator = context.locator(selector).first
                if await locator.count() > 0:
                    await locator.set_input_files(str(image_path))
                    await _action_pause()
                    return True
            except Exception as exc:
                logger.debug("Direct file input failed (%s): %s", selector, exc)
    return False


async def _candidate_locators(
    context: Page | Frame,
    selectors: str | list[str],
    *,
    limit: int = 10,
) -> list[tuple[Any, str]]:
    candidates = []
    for selector in _as_list(selectors):
        try:
            locator_group = context.locator(selector)
            count = await locator_group.count()
            for index in range(min(count, limit)):
                locator = locator_group.nth(index)
                has_box = await locator.evaluate(
                    """
                    (node) => {
                      const rect = node.getBoundingClientRect();
                      const style = window.getComputedStyle(node);
                      return rect.width > 0
                        && rect.height > 0
                        && style.display !== 'none'
                        && style.pointerEvents !== 'none';
                    }
                    """
                )
                if has_box:
                    candidates.append((locator, selector))
        except Exception as exc:
            logger.debug("Candidate locator lookup failed (%s): %s", selector, exc)
    return candidates


async def _click_locator(locator: Any) -> None:
    try:
        await locator.click(timeout=3000)
    except Exception:
        await locator.evaluate("(node) => node.click()")
    await _action_pause()


async def _set_files_from_click(page: Page, locator: Any, image_path: Path) -> bool:
    try:
        async with page.expect_file_chooser(timeout=5000) as chooser_info:
            await _click_locator(locator)
        file_chooser = await chooser_info.value
        await file_chooser.set_files(str(image_path))
        await _action_pause()
        return True
    except PlaywrightTimeoutError:
        return False


async def _click_tistory_attach_photo_item(page: Page, image_path: Path) -> bool:
    for context in await _upload_control_contexts(page):
        for attach_button, attach_selector in await _candidate_locators(
            context,
            POST_WRITE_IMAGE_ATTACH_BTN,
        ):
            try:
                await _click_locator(attach_button)
                await _action_pause(0.5)

                for menu_context in [page, *page.frames]:
                    for menu_item, menu_selector in await _candidate_locators(
                        menu_context,
                        POST_WRITE_IMAGE_MENU_ITEM,
                    ):
                        if await _set_files_from_click(page, menu_item, image_path):
                            return True
                        logger.debug(
                            "Photo menu item did not open chooser: %s", menu_selector
                        )
                logger.debug(
                    "Attach menu opened without a visible photo item: %s",
                    attach_selector,
                )
            except Exception as exc:
                logger.debug("Attach photo upload failed (%s): %s", attach_selector, exc)
    return False


async def _click_upload_button_with_file_chooser(
    page: Page,
    image_path: Path,
) -> bool:
    for context in await _upload_control_contexts(page):
        for button, selector in await _candidate_locators(
            context,
            POST_WRITE_IMAGE_UPLOAD_BTN,
        ):
            if await _set_files_from_click(page, button, image_path):
                logger.info("Clicked direct image upload selector: %s", selector)
                return True
            logger.debug("File chooser did not open for selector: %s", selector)

    return await _click_tistory_attach_photo_item(page, image_path)


async def wait_for_upload_complete(
    page: Page,
    timeout: int = 15000,
    initial_sources: set[str] | None = None,
) -> bool:
    """이미지가 에디터에 추가될 때까지 기다립니다."""
    initial_sources = initial_sources or set()
    deadline = asyncio.get_running_loop().time() + timeout / 1000
    while asyncio.get_running_loop().time() < deadline:
        current_sources = await _image_sources(page)
        if current_sources - initial_sources:
            return True
        await asyncio.sleep(0.5)

    raise TimeoutError(
        "Upload completion timeout",
        details={"timeout": timeout, "initial_image_count": len(initial_sources)},
    )


@retry_on_error
async def upload_image(
    page: Page,
    image_path: str | Path,
    wait_for_complete: bool = True,
    allow_unrestricted_path: bool = False,
) -> dict[str, Any]:
    """단일 이미지를 티스토리 에디터에 업로드합니다."""
    resolved_path = _validate_image_file(image_path, allow_unrestricted_path)
    initial_sources = await _image_sources(page)

    uploaded = await _click_upload_button_with_file_chooser(page, resolved_path)
    if not uploaded:
        uploaded = await _set_file_input_directly(page, resolved_path)

    if not uploaded:
        raise ElementNotFoundError(
            "Image upload control not found",
            details={
                "button_selectors": POST_WRITE_IMAGE_UPLOAD_BTN,
                "attach_button_selectors": POST_WRITE_IMAGE_ATTACH_BTN,
                "menu_item_selectors": POST_WRITE_IMAGE_MENU_ITEM,
                "file_input_selectors": POST_WRITE_FILE_INPUT,
            },
        )

    if wait_for_complete:
        await wait_for_upload_complete(page, initial_sources=initial_sources)

    return {
        "success": True,
        "file": str(resolved_path),
        "message": f"Image uploaded successfully: {resolved_path.name}",
    }


def decode_base64_image(base64_string: str) -> tuple[bytes, str]:
    """Base64 인코딩 이미지를 바이트와 확장자로 변환합니다."""
    try:
        if base64_string.startswith("data:image/"):
            header, encoded = base64_string.split(",", 1)
            mime_type = header.split(";")[0].split(":")[1]
            extension = "." + mime_type.split("/")[1]
        else:
            encoded = base64_string
            extension = ".png"

        return base64.b64decode(encoded), extension
    except Exception as exc:
        raise UploadError(
            f"Failed to decode base64 image: {exc}",
            details={"error": str(exc)},
        ) from exc


@retry_on_error
async def upload_base64_image(
    page: Page,
    base64_string: str,
    filename: Optional[str] = None,
    wait_for_complete: bool = True,
) -> dict[str, Any]:
    """Base64 인코딩 이미지를 임시 파일로 저장한 뒤 업로드합니다."""
    temp_path: Path | None = None
    try:
        image_bytes, extension = decode_base64_image(base64_string)
        filename = filename or f"image{extension}"

        suffix = Path(filename).suffix or extension
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temp_file:
            temp_file.write(image_bytes)
            temp_path = Path(temp_file.name)

        return await upload_image(
            page,
            temp_path,
            wait_for_complete=wait_for_complete,
            allow_unrestricted_path=True,
        )
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()


async def upload_images(
    page: Page,
    images: list[str],
    wait_for_complete: bool = True,
) -> list[dict[str, Any]]:
    """여러 이미지를 순서대로 업로드합니다."""
    results = []
    for image in images:
        if image.startswith("data:image/"):
            result = await upload_base64_image(
                page,
                image,
                wait_for_complete=wait_for_complete,
            )
        else:
            result = await upload_image(page, image, wait_for_complete=wait_for_complete)
        results.append(result)
        await _action_pause()
    return results
