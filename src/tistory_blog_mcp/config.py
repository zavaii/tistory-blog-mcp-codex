"""프로젝트 설정 관리."""

import os
from pathlib import Path
import re
from typing import Any
from urllib.parse import urlparse

from dotenv import dotenv_values, load_dotenv


project_root = Path(__file__).parent.parent.parent
env_path = project_root / ".env"
env_file_values = dotenv_values(env_path)
load_dotenv(env_path)


def _env_value(name: str, default: str = "") -> str:
    value = os.getenv(name)
    if value:
        return value

    file_value = env_file_values.get(name)
    if file_value:
        return str(file_value)

    return default


def _bool_from_env(name: str, default: str = "false") -> bool:
    return _env_value(name, default).strip().lower() in {"1", "true", "yes", "on"}


BLOG_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,62}$")


def normalize_tistory_blog_name(value: str | None) -> str:
    """TISTORY_BLOG_NAME 입력값을 티스토리 서브도메인으로 정규화합니다."""
    raw = (value or "").strip()
    if not raw:
        return ""

    # 흔한 오타인 https//sample.tistory.com 도 URL처럼 처리합니다.
    raw = re.sub(r"^(https?)//", r"\1://", raw, flags=re.IGNORECASE)
    parse_target = raw if "://" in raw else f"//{raw}"
    parsed = urlparse(parse_target)
    host = (parsed.netloc or parsed.path.split("/", 1)[0]).strip().strip("/")

    if host.endswith(".tistory.com"):
        host = host.removesuffix(".tistory.com")

    return host.strip().strip("/")


class Config:
    """티스토리 MCP 설정."""

    # 티스토리 블로그 주소의 서브도메인 부분입니다.
    # 예: https://sample.tistory.com -> sample
    TISTORY_BLOG_NAME: str = normalize_tistory_blog_name(
        _env_value("TISTORY_BLOG_NAME")
        or _env_value("TISTORY_BLOG_ID")
    )

    # 카카오/티스토리 로그인 계정. 저장 세션이 있으면 비워도 됩니다.
    TISTORY_LOGIN_ID: str = (
        _env_value("TISTORY_LOGIN_ID")
        or _env_value("TISTORY_BLOG_ID")
    ).strip()
    TISTORY_LOGIN_PASSWORD: str = (
        _env_value("TISTORY_LOGIN_PASSWORD")
        or _env_value("TISTORY_BLOG_PASSWORD")
    )

    HEADLESS: bool = _bool_from_env("HEADLESS", "true")
    SLOW_MO: int = int(_env_value("SLOW_MO", "0"))
    ACTION_DELAY_SECONDS: float = float(_env_value("ACTION_DELAY_SECONDS", "0.8"))

    LOG_LEVEL: str = _env_value("LOG_LEVEL", "INFO").upper()
    SAVE_DEBUG_ARTIFACTS: bool = _bool_from_env("SAVE_DEBUG_ARTIFACTS", "false")

    SESSION_STORAGE_PATH: str = _env_value(
        "SESSION_STORAGE_PATH",
        "playwright-state/tistory-auth.json",
    )
    SESSION_VALIDITY_HOURS: int = int(_env_value("SESSION_VALIDITY_HOURS", "72"))
    MANUAL_LOGIN_TIMEOUT_SECONDS: int = int(
        _env_value("MANUAL_LOGIN_TIMEOUT_SECONDS", "180")
    )

    IMAGE_UPLOAD_ALLOWED_DIRS: list[str] = [
        path.strip()
        for path in _env_value("IMAGE_UPLOAD_ALLOWED_DIRS", "blog-images").split(",")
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
        if not BLOG_NAME_PATTERN.fullmatch(cls.TISTORY_BLOG_NAME):
            raise ValueError(
                "TISTORY_BLOG_NAME이 유효하지 않습니다. "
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
