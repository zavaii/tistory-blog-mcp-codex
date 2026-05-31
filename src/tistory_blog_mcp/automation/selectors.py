"""티스토리 DOM 셀렉터 정의."""

from typing import TypeAlias


Selector: TypeAlias = str | list[str]


class TistorySelectors:
    """티스토리 UI 변경에 대비한 대체 셀렉터 묶음."""

    LOGIN = {
        "kakao_login": [
            "a.link_kakao_id",
            "a[href*='kakao']",
            "a:has-text('카카오계정으로 로그인')",
            "button:has-text('카카오')",
            "a:has-text('카카오계정 로그인')",
            "a:has-text('카카오 로그인')",
        ],
        "id_input": [
            "input[name='loginId']",
            "input#loginId--1",
            "input[type='email']",
            "input[name='email']",
            "input[placeholder*='카카오메일']",
            "input[placeholder*='이메일']",
        ],
        "pw_input": [
            "input[name='password']",
            "input#password--2",
            "input[type='password']",
            "input[placeholder*='비밀번호']",
        ],
        "login_btn": [
            "button[type='submit']",
            "button:has-text('로그인')",
            "input[type='submit']",
        ],
    }

    POST_WRITE = {
        "title_input": [
            "textarea[name='title']",
            "input[name='title']",
            "textarea[placeholder*='제목']",
            "input[placeholder*='제목']",
            ".textarea_tit",
            ".inp_tit",
            "[contenteditable='true'][data-placeholder*='제목']",
        ],
        "content_frame": [
            "iframe#editEntry",
            "iframe[name='editor']",
            "iframe[title*='본문']",
            "iframe[src*='editor']",
            "iframe",
        ],
        "content_body": [
            "body[contenteditable='true']",
            "#tinymce",
            ".mce-content-body",
            ".ProseMirror",
            "[contenteditable='true'][role='textbox']",
            "[contenteditable='true']",
            "textarea[name='content']",
            "textarea[placeholder*='내용']",
        ],
        "category_select": [
            "select[name='category']",
            "select[name='categoryId']",
            "button:has-text('카테고리')",
            "[role='button']:has-text('카테고리')",
        ],
        "tag_input": [
            "input[placeholder*='태그']",
            "textarea[placeholder*='태그']",
            "input[name='tag']",
            ".tag_input input",
        ],
        "complete_btn": [
            "button:has-text('완료')",
            "button:has-text('발행')",
            "button[type='submit']",
            ".btn_publish",
            ".btn_done",
        ],
        "final_publish_btn": [
            "button#publish-btn",
            "#publish-btn",
            "button:has-text('공개 발행')",
            "button:has-text('발행')",
            "button:has-text('확인')",
            ".btn_publish",
            ".btn_confirm",
        ],
        "draft_btn": [
            "a.action:has-text('임시저장')",
            "button:has-text('임시저장')",
            "a:has-text('임시저장')",
            "[role='button']:has-text('임시저장')",
            "button:has-text('저장')",
            ".btn_save",
            ".btn_draft",
        ],
        "image_upload_btn": [
            "button[aria-label*='사진']",
            "button[title*='사진']",
            "button:has-text('사진')",
            "button:has-text('이미지')",
            "button[data-name='image']",
            ".btn_photo",
        ],
        "image_attach_btn": [
            "[role='button'][aria-label='첨부']",
            ".mce-menubtn[aria-label='첨부']",
            "button:has(.mce-i-image)",
            "#attach-layer-btn",
        ],
        "image_menu_item": [
            "#attach-image",
            "[role='menuitem']#attach-image",
            ".mce-tistory-attach-item:has-text('사진')",
            ".mce-menu [role='menuitem']:has-text('사진')",
        ],
        "file_input": [
            "input[type='file']",
        ],
        "uploaded_image": [
            "img[src*='tistory']",
            "img[src*='daumcdn']",
            "img",
        ],
    }


LOGIN_KAKAO_BUTTON = TistorySelectors.LOGIN["kakao_login"]
LOGIN_ID_INPUT = TistorySelectors.LOGIN["id_input"]
LOGIN_PW_INPUT = TistorySelectors.LOGIN["pw_input"]
LOGIN_BTN = TistorySelectors.LOGIN["login_btn"]

POST_WRITE_TITLE = TistorySelectors.POST_WRITE["title_input"]
POST_WRITE_CONTENT_FRAME = TistorySelectors.POST_WRITE["content_frame"]
POST_WRITE_CONTENT_BODY = TistorySelectors.POST_WRITE["content_body"]
POST_WRITE_CATEGORY_SELECT = TistorySelectors.POST_WRITE["category_select"]
POST_WRITE_TAG_INPUT = TistorySelectors.POST_WRITE["tag_input"]
POST_WRITE_COMPLETE_BTN = TistorySelectors.POST_WRITE["complete_btn"]
POST_WRITE_FINAL_PUBLISH_BTN = TistorySelectors.POST_WRITE["final_publish_btn"]
POST_WRITE_DRAFT_BTN = TistorySelectors.POST_WRITE["draft_btn"]
POST_WRITE_IMAGE_UPLOAD_BTN = TistorySelectors.POST_WRITE["image_upload_btn"]
POST_WRITE_IMAGE_ATTACH_BTN = TistorySelectors.POST_WRITE["image_attach_btn"]
POST_WRITE_IMAGE_MENU_ITEM = TistorySelectors.POST_WRITE["image_menu_item"]
POST_WRITE_FILE_INPUT = TistorySelectors.POST_WRITE["file_input"]
POST_WRITE_UPLOADED_IMAGE = TistorySelectors.POST_WRITE["uploaded_image"]
