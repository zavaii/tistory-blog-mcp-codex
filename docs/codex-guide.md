# Codex 연동 가이드

## 1. 환경 변수

저장소 루트에 `.env`를 만들고 최소한 `TISTORY_BLOG_NAME`을 설정합니다.

```env
TISTORY_BLOG_NAME=sample
HEADLESS=false
SESSION_STORAGE_PATH=playwright-state/tistory-auth.json
```

저장 세션이 없으면 첫 도구 호출 때 브라우저가 열립니다. 카카오/티스토리 로그인을 완료하면 세션이 `SESSION_STORAGE_PATH`에 저장됩니다.

## 2. MCP 설정

`~/.codex/config.toml`에 `codex_mcp_config.example.toml` 내용을 추가하고 `cwd`를 실제 경로로 바꿉니다.

## 3. 사용 예

```text
티스토리에 임시저장 글 만들어줘.
제목: MCP 테스트
본문: Codex가 티스토리 MCP로 입력한 글입니다.
```

발행이 필요하면 명시적으로 `publish=true`를 사용하도록 요청하세요.

## 4. 주의사항

- 티스토리 Open API가 종료되어 브라우저 자동화를 사용합니다.
- 카카오 로그인, 2단계 인증, 보안 확인은 수동 처리가 필요할 수 있습니다.
- UI 셀렉터는 티스토리 에디터 변경 시 보정이 필요할 수 있습니다.
