# 티스토리 블로그 MCP 서버

Playwright 기반 티스토리 블로그 자동화를 위한 Model Context Protocol(MCP) 서버입니다. Codex 같은 MCP 클라이언트가 티스토리 글쓰기 화면을 열고 글을 임시저장하거나 발행할 수 있도록 합니다.

티스토리 Open API는 종료 공지가 있었기 때문에 이 프로젝트는 API 호출이 아니라 브라우저 자동화와 저장 세션을 사용합니다.

- 티스토리 Open API 문서: https://tistory.github.io/document-tistory-apis/apis/
- 티스토리 Open API 종료 공지: https://notice.tistory.com/2664

## 주요 기능

- MCP STDIO 서버
- Codex 친화적 지연 초기화
- Playwright storage state 기반 티스토리 세션 저장/재사용
- 카카오/티스토리 로그인 수동 세션 저장 지원
- 티스토리 글 작성 후 임시저장 또는 발행
- 카테고리 목록 조회
- 이미지 업로드 경로 제한

## 설치

```bash
uv sync
uv run playwright install chromium
cp .env.example .env
```

`.env` 예시:

```env
TISTORY_BLOG_NAME=sample
TISTORY_LOGIN_ID=
TISTORY_LOGIN_PASSWORD=
HEADLESS=false
SLOW_MO=100
ACTION_DELAY_SECONDS=0.8
LOG_LEVEL=INFO
SESSION_STORAGE_PATH=playwright-state/tistory-auth.json
IMAGE_UPLOAD_ALLOWED_DIRS=blog-images
SAVE_DEBUG_ARTIFACTS=false
```

`TISTORY_BLOG_NAME`은 `https://sample.tistory.com`의 `sample` 부분입니다. 최초 실행은 `HEADLESS=false`로 두고 브라우저에서 직접 로그인해 세션을 저장하는 방식을 권장합니다.

## Codex 연동

`~/.codex/config.toml`에 다음을 추가합니다. `cwd`는 실제 경로로 바꾸세요.

```toml
[mcp_servers."tistory-blog"]
command = "uv"
args = ["run", "tistory-blog-mcp"]
cwd = "/absolute/path/to/tistory-blog-mcp-codex"
startup_timeout_sec = 30
tool_timeout_sec = 300
default_tools_approval_mode = "prompt"
enabled_tools = [
  "tistory_blog_create_post",
  "tistory_blog_save_draft",
  "tistory_blog_list_categories",
]

[mcp_servers."tistory-blog".env]
PYTHONIOENCODING = "utf-8"
HEADLESS = "false"
SLOW_MO = "100"
ACTION_DELAY_SECONDS = "0.8"
LOG_LEVEL = "INFO"
IMAGE_UPLOAD_ALLOWED_DIRS = "blog-images"
SAVE_DEBUG_ARTIFACTS = "false"
```

## MCP Tools

### `tistory_blog_create_post`

글을 작성합니다. `publish=false`가 기본값이라 기본 동작은 임시저장입니다.

파라미터:

- `title` 필수
- `content` 필수
- `blog_name` 선택
- `category` 선택
- `tags` 선택
- `images` 선택
- `publish` 선택, 기본 `false`

### `tistory_blog_save_draft`

글을 작성하고 임시저장합니다. 입력 파라미터는 `tistory_blog_create_post`에서 `publish`를 제외한 값과 같습니다.

### `tistory_blog_list_categories`

티스토리 관리 화면에서 카테고리 후보를 조회합니다.

## 직접 실행

```bash
uv run tistory-blog-mcp
```

STDIO MCP 서버이므로 단독 실행하면 입력을 기다립니다. 일반적으로 Codex가 실행하도록 설정합니다.

## 검증

```bash
uv run python -m compileall -q src tests test_mcp_tools.py main.py
uv run pytest -q
```

실제 로그인/글쓰기 검증은 티스토리 계정과 브라우저 세션이 필요합니다.
