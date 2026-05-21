from tistory_blog_mcp.server import TistoryBlogMCPServer


def test_server_constructs_without_browser_initialization():
    server = TistoryBlogMCPServer()

    assert server.browser is None
    assert server.context is None
    assert server.session_manager is None
