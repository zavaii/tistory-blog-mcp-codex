"""티스토리 MCP 도구 메타데이터 스모크 테스트."""

from tistory_blog_mcp.mcp.tools import get_tools_list


def main() -> None:
    tools = get_tools_list()
    print(f"등록된 티스토리 MCP 도구: {len(tools)}개")
    for tool in tools:
        print(f"- {tool['name']}: {tool['description']}")


if __name__ == "__main__":
    main()
