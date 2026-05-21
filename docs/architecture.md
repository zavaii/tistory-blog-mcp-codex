# 아키텍처

## 흐름

1. Codex가 MCP 서버에서 도구 목록을 조회합니다.
2. 첫 도구 호출 시 Playwright 브라우저를 시작합니다.
3. `SessionManager`가 저장된 storage state를 검증합니다.
4. 세션이 없으면 티스토리 로그인 화면을 열고 수동 로그인을 기다립니다.
5. 자동화 레이어가 티스토리 관리 화면에서 글쓰기, 임시저장, 발행, 카테고리 조회를 수행합니다.

## 주요 모듈

- `src/tistory_blog_mcp/server.py`: MCP STDIO 서버
- `src/tistory_blog_mcp/mcp/tools.py`: Tool metadata와 핸들러
- `src/tistory_blog_mcp/services/session_manager.py`: 세션 저장/복원
- `src/tistory_blog_mcp/automation/login.py`: 로그인 및 세션 검증
- `src/tistory_blog_mcp/automation/post_actions.py`: 글쓰기 자동화
- `src/tistory_blog_mcp/automation/category_actions.py`: 카테고리 조회
- `src/tistory_blog_mcp/automation/image_upload.py`: 이미지 업로드

## 제약

티스토리 Open API 종료로 인해 안정성은 공식 API가 아니라 현재 웹 UI 구조에 의존합니다. 그래서 셀렉터는 대체 후보를 여러 개 유지하고, 실패 시 디버그 trace/스크린샷 저장 옵션을 제공합니다.
