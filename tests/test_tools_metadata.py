from tistory_blog_mcp.mcp.tools import TOOLS_METADATA, get_tools_list


def test_tool_names_are_tistory_specific():
    names = set(TOOLS_METADATA)

    assert names == {
        "tistory_blog_create_post",
        "tistory_blog_save_draft",
        "tistory_blog_list_categories",
    }


def test_create_post_defaults_to_draft():
    schema = TOOLS_METADATA["tistory_blog_create_post"]["inputSchema"]

    assert schema["properties"]["publish"]["default"] is False
    assert schema["required"] == ["title", "content"]


def test_get_tools_list_returns_metadata_values():
    tools = get_tools_list()

    assert len(tools) == 3
    assert {tool["name"] for tool in tools} == set(TOOLS_METADATA)
