"""프로젝트 설정 관리."""

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


project_root = Path(__file__).parent.parent.parent
load_dotenv(project_root / ".env")


def _bool_from_env(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """티스토리 MCP 설정."""

    # 티스토리 블로그 주소의 서브도메인 부분입니다.
    # 예: https://sample.tistory.com -> sample
    TISTORY_BLOG_NAME: str = (
        os.getenv("TISTORY_BLOG_NAME")
        or os.getenv("TISTORY_BLOG_ID")
        or ""
    ).strip()

    # 카카오/티스토리 로그인 계정. 저장 세션이 있으면 비워도 됩니다.
    TISTORY_LOGIN_ID: str = (
        os.getenv("TISTORY_LOGIN_ID")
        or os.getenv("TISTORY_BLOG_ID")
        or ""
    ).strip()
    TISTORY_LOGIN_PASSWORD: str = (
        os.getenv("TISTORY_LOGIN_PASSWORD")
        or os.getenv("TISTORY_BLOG_PASSWORD")
        or ""
    )

    HEADLESS: bool = _bool_from_env("HEADLESS", "true")
    SLOW_MO: int = int(os.getenv("SLOW_MO", "0"))

    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()
    SAVE_DEBUG_ARTIFACTS: bool = _bool_from_env("SAVE_DEBUG_ARTIFACTS", "false")

    SESSION_STORAGE_PATH: str = os.getenv(
        "SESSION_STORAGE_PATH", "playwright-state/tistory-auth.json"
    )
    SESSION_VALIDITY_HOURS: int = int(os.getenv("SESSION_VALIDITY_HOURS", "72"))
    MANUAL_LOGIN_TIMEOUT_SECONDS: int = int(
        os.getenv("MANUAL_LOGIN_TIMEOUT_SECONDS", "180")
    )

    IMAGE_UPLOAD_ALLOWED_DIRS: list[str] = [
        path.strip()
        for path in os.getenv("IMAGE_UPLOAD_ALLOWED_DIRS", "blog-images").split(",")
        if path.strip()
    ]

    BROWSER_ARGS: list[str] = [
        "--disable-blink-features=AutomationControlled",
        "--disable-dev-shm-usage",
    ]

    USER_AGENT: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )

    VIEWPORT: dict[str, int] = {"width": 1920, "height": 1080}

    @classmethod
    def validate(cls) -> None:
        """설정 유효성 검사."""
        if not cls.TISTORY_BLOG_NAME:
            raise ValueError(
                "TISTORY_BLOG_NAME이 설정되지 않았습니다. "
                "예: sample.tistory.com이면 TISTORY_BLOG_NAME=sample"
            )

    @classmethod
    def get_blog_manage_url(cls, path: str = "") -> str:
        normalized = path if path.startswith("/") or not path else f"/{path}"
        return f"https://{cls.TISTORY_BLOG_NAME}.tistory.com/manage{normalized}"

    @classmethod
    def get_browser_config(cls) -> dict[str, Any]:
        return {
            "headless": cls.HEADLESS,
            "args": cls.BROWSER_ARGS,
            "slow_mo": cls.SLOW_MO,
        }

    @classmethod
    def get_context_config(cls) -> dict[str, Any]:
        return {
            "user_agent": cls.USER_AGENT,
            "viewport": cls.VIEWPORT,
            "locale": "ko-KR",
            "timezone_id": "Asia/Seoul",
        }


config = Config()


def get_browser_config() -> dict[str, Any]:
    return config.get_browser_config()


def get_context_config() -> dict[str, Any]:
    return config.get_context_config()


def get_allowed_image_dirs() -> list[Path]:
    allowed_dirs = []
    for raw_path in config.IMAGE_UPLOAD_ALLOWED_DIRS:
        path = Path(raw_path).expanduser()
        if not path.is_absolute():
            path = project_root / path
        allowed_dirs.append(path.resolve())
    return allowed_dirs
