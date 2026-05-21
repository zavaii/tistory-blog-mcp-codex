# AGENTS.md

이 저장소는 Codex에서 사용하는 티스토리 블로그 MCP 서버입니다. 사용자와의 대화는 기본적으로 한국어로 답합니다.

## 프로젝트 개요

Playwright 기반 티스토리 블로그 자동화 MCP 서버입니다. 티스토리 Open API는 종료되어, 이 프로젝트는 저장된 브라우저 세션과 티스토리 관리 화면 자동화를 사용합니다.

## 개발 환경

```bash
uv sync
uv run playwright install chromium
uv run tistory-blog-mcp
```

## Codex MCP 설정

Codex 설정 예시는 `codex_mcp_config.example.toml`과 `docs/codex-guide.md`를 기준으로 유지합니다. 서버는 Codex가 세션 시작 시 도구 목록을 안정적으로 조회할 수 있도록, 브라우저와 티스토리 로그인 초기화를 첫 도구 호출 시점까지 지연합니다.

## 주요 경로

- `src/tistory_blog_mcp/server.py`: MCP 서버 진입점
- `src/tistory_blog_mcp/mcp/tools.py`: MCP Tool 정의 및 핸들러
- `src/tistory_blog_mcp/automation/`: Playwright 자동화
- `src/tistory_blog_mcp/services/session_manager.py`: 티스토리 세션 저장/복원
- `docs/codex-guide.md`: Codex 연동 가이드

## 환경 변수

```env
TISTORY_BLOG_NAME=
TISTORY_LOGIN_ID=
TISTORY_LOGIN_PASSWORD=
HEADLESS=false
SLOW_MO=100
LOG_LEVEL=INFO
IMAGE_UPLOAD_ALLOWED_DIRS=blog-images
SAVE_DEBUG_ARTIFACTS=false
```

`TISTORY_BLOG_NAME`은 `sample.tistory.com`의 `sample` 부분입니다. 저장 세션이 있으면 로그인 ID와 비밀번호는 비워도 됩니다.

## 검증

작은 변경은 가능한 한 다음 순서로 확인합니다.

```bash
uv run python -m compileall -q src tests test_mcp_tools.py main.py
uv run pytest -q
```

실제 로그인, 글 작성, 카테고리 조회 검증은 티스토리 계정과 Playwright 브라우저 세션이 필요합니다.
