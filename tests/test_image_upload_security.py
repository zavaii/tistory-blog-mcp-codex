from pathlib import Path

import pytest

from tistory_blog_mcp.automation.image_upload import validate_image_path_allowed
from tistory_blog_mcp.automation.selectors import (
    POST_WRITE_IMAGE_ATTACH_BTN,
    POST_WRITE_IMAGE_MENU_ITEM,
)
from tistory_blog_mcp.config import config
from tistory_blog_mcp.utils.exceptions import UploadError


def test_validate_image_path_allows_configured_directory(tmp_path, monkeypatch):
    allowed_dir = tmp_path / "blog-images"
    allowed_dir.mkdir()
    image = allowed_dir / "sample.png"
    image.write_bytes(b"fake")

    monkeypatch.setattr(config, "IMAGE_UPLOAD_ALLOWED_DIRS", [str(allowed_dir)])

    assert validate_image_path_allowed(image) == image.resolve()


def test_validate_image_path_rejects_outside_directory(tmp_path, monkeypatch):
    allowed_dir = tmp_path / "blog-images"
    outside_dir = tmp_path / "outside"
    allowed_dir.mkdir()
    outside_dir.mkdir()
    image = outside_dir / "sample.png"
    image.write_bytes(b"fake")

    monkeypatch.setattr(config, "IMAGE_UPLOAD_ALLOWED_DIRS", [str(allowed_dir)])

    with pytest.raises(UploadError):
        validate_image_path_allowed(Path(image))


def test_image_upload_selectors_cover_tistory_attach_menu():
    assert "[role='button'][aria-label='첨부']" in POST_WRITE_IMAGE_ATTACH_BTN
    assert "#attach-image" in POST_WRITE_IMAGE_MENU_ITEM
