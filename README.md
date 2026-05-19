# auto-post-ai-news

Agent tự động tìm kiếm bài đăng về AI từ nhiều nguồn và tự động đăng lên Facebook Fanpage.

## Tính năng

- **Crawl tự động** tin tức AI từ nhiều nguồn RSS (TechCrunch AI, MIT AI, OpenAI Blog, Google AI Blog, VnExpress Khoa học, v.v.)
- **Lọc thông minh** bài viết theo keyword liên quan đến AI (AI, machine learning, deep learning, LLM, GPT, trí tuệ nhân tạo...)
- **Format bài đăng** phù hợp Facebook (hỗ trợ tiếng Việt và tiếng Anh, kèm hashtags)
- **Đăng tự động** lên Facebook Fanpage qua Graph API (text, link, photo posts)
- **Tránh trùng lặp** bằng cách lưu bài đã đăng vào database SQLite
- **Chạy định kỳ** theo schedule cấu hình được (mặc định mỗi 60 phút)

## Cài đặt

```bash
pip install -e ".[test]"
```

## Cấu hình

Sao chép `.env.example` thành `.env` rồi điền giá trị:

```bash
cp .env.example .env
```

### Biến môi trường bắt buộc

| Biến | Mô tả |
|------|--------|
| `FB_PAGE_ACCESS_TOKEN` | Facebook Page Access Token (cần permissions `pages_manage_posts`, `pages_read_engagement`) |
| `FB_PAGE_ID` | Facebook Page ID |

### Biến môi trường tùy chọn

| Biến | Mặc định | Mô tả |
|------|----------|--------|
| `FB_API_VERSION` | `v21.0` | Facebook Graph API version |
| `FB_AGENT_INTERVAL_MINUTES` | `60` | Chu kỳ crawl và đăng bài (phút) |
| `FB_AGENT_MAX_POSTS_PER_RUN` | `5` | Số bài tối đa mỗi lần chạy |
| `FB_AGENT_RSS_FEEDS` | *(7 nguồn mặc định)* | Danh sách RSS feeds (phân cách bằng dấu phẩy) |
| `FB_AGENT_KEYWORDS` | *(13 keywords mặc định)* | Keywords lọc bài viết (phân cách bằng dấu phẩy) |
| `FB_AGENT_LANGUAGE` | `vi` | Ngôn ngữ bài đăng (`vi` hoặc `en`) |
| `DATABASE_URL` | `sqlite+aiosqlite:///./data/agent.db` | Database URL |

## Cách sử dụng

### Chạy một lần (one-shot)

```bash
python -m auto_post_ai_news.runner
```

### Chạy liên tục (loop)

```bash
python -m auto_post_ai_news.runner --loop
```

### Dùng CLI entry point

```bash
auto-post-ai-news           # one-shot
auto-post-ai-news --loop    # continuous
```

## Lấy Facebook Page Access Token

1. Truy cập [Facebook Developer Console](https://developers.facebook.com/apps/)
2. Tạo hoặc chọn app
3. Vào **Tools** → [Graph API Explorer](https://developers.facebook.com/tools/explorer/)
4. Chọn Page, cấp permissions: `pages_manage_posts`, `pages_read_engagement`
5. Generate token → copy vào `.env`

> **Lưu ý:** Token từ Graph API Explorer chỉ tồn tại ngắn hạn. Để dùng lâu dài, bạn cần tạo long-lived token hoặc dùng System User token.

## Các nguồn RSS mặc định

- The Hacker News
- TechCrunch AI
- Artificial Intelligence News
- MIT AI News
- OpenAI Blog
- Google AI Blog
- VnExpress Khoa học Công nghệ

## Chạy tests

```bash
pytest tests/ -v
```

## Cấu trúc project

```
auto-post-ai-news/
├── src/auto_post_ai_news/
│   ├── __init__.py
│   ├── config.py         # Cấu hình từ .env
│   ├── crawler.py        # Multi-source RSS crawler
│   ├── processor.py      # Format bài đăng (VI/EN)
│   ├── poster.py         # Facebook Graph API client
│   ├── models.py         # SQLAlchemy model (dedupe)
│   └── runner.py         # Orchestrator + scheduler
├── tests/
│   └── test_agent.py
├── .env.example
├── pyproject.toml
└── README.md
```

## License

MIT
