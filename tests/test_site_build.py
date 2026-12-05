import datetime as dt
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def recent_date():
    """今天。Hugo 默认不构建未来日期，所以「要进首页」的测试用今天而不是远期日期。"""
    return dt.date.today().isoformat()


def build_site(tmp_path):
    public = tmp_path / "public"
    subprocess.run(
        [
            "hugo",
            "--source",
            str(ROOT),
            "--destination",
            str(public),
            "--quiet",
        ],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return public


def read_page(public, *parts):
    return public.joinpath(*parts, "index.html").read_text(encoding="utf-8")


@pytest.fixture
def temp_bundles():
    created = []

    def add(kind, slug, title, date="2026-01-01", zhihu_id=None, lastmod=None):
        bundle = ROOT / "content" / kind / slug
        bundle.mkdir(parents=True)
        zhihu_id_line = f'zhihu_id: "{zhihu_id}"\n' if zhihu_id else ""
        lastmod_line = f"lastmod: {lastmod}\n" if lastmod else ""
        (bundle / "index.md").write_text(
            f'---\ntitle: "{title}"\ndate: {date}\ntype: {kind}\n'
            f"{lastmod_line}{zhihu_id_line}---\n\n测试正文\n",
            encoding="utf-8",
        )
        created.append(bundle)
        return bundle

    yield add
    for bundle in reversed(created):
        shutil.rmtree(bundle, ignore_errors=True)


@pytest.fixture
def temp_likes():
    path = ROOT / "data" / "likes.json"
    backup = path.read_bytes() if path.exists() else None

    def write(data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    yield write
    if backup is None:
        path.unlink(missing_ok=True)
    else:
        path.write_bytes(backup)


@pytest.fixture
def temp_stats():
    path = ROOT / "data" / "zhihu_stats.json"
    backup = path.read_bytes() if path.exists() else None

    def write(data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    yield write
    if backup is None:
        path.unlink(missing_ok=True)
    else:
        path.write_bytes(backup)


STATS_FIXTURE = {
    "version": 1,
    "generated_at": "2026-01-04T12:00:00+08:00",
    "items": [
        {
            "source": "blog",
            "kind": "posts",
            "id": "posts/a",
            "title": "BLOG-A",
            "url": "https://example.com/posts/a/",
            "rel_path": "/posts/a/",
            "date": "2026-01-01",
            "lastmod": "2026-01-01",
            "words": 400,
            "minutes": 1,
            "votes": 0,
            "comments": 0,
            "site_likes": 0,
            "duplicate": False,
        },
        {
            "source": "zhihu",
            "kind": "answers",
            "id": "z1",
            "title": "ZHIHU-B",
            "url": "https://example.com/zhihu-archive/answers/z1/",
            "rel_path": "/answers/z1/",
            "date": "2026-01-02",
            "lastmod": "2026-01-02",
            "words": 400,
            "minutes": 1,
            "votes": 7,
            "comments": 2,
            "site_likes": 0,
            "duplicate": False,
        },
        {
            "source": "zhihu",
            "kind": "answers",
            "id": "z2",
            "title": "ZHIHU-C",
            "url": "https://example.com/zhihu-archive/answers/z2/",
            "rel_path": "/answers/z2/",
            "date": "2026-01-03",
            "lastmod": "2026-01-04",
            "words": 400,
            "minutes": 1,
            "votes": 5,
            "comments": 1,
            "site_likes": 0,
            "duplicate": True,
        },
    ],
}


@pytest.fixture
def temp_output_stats():
    path = ROOT / "data" / "output_stats.json"
    backup = path.read_bytes() if path.exists() else None

    def write(data):
        if data is None:
            path.unlink(missing_ok=True)
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    yield write
    if backup is None:
        path.unlink(missing_ok=True)
    else:
        path.write_bytes(backup)


def stats_entry(
    kind, item_id, title, votes, words=100, minutes=1, comments=0, deleted=False
):
    return {
        "kind": kind,
        "id": item_id,
        "title": title,
        "url": f"https://www.zhihu.com/{item_id}",
        "rel_path": f"/{kind}/{item_id}/",
        "created": "2026-01-01",
        "deleted": deleted,
        "voteup_count": votes,
        "comment_count": comments,
        "word_count": words,
        "reading_minutes": minutes,
    }


def test_ranking_page_sorts_by_votes_and_shows_totals(tmp_path, temp_stats):
    temp_stats(
        {
            "generated_at": "2026-01-01T00:00:00+00:00",
            "totals": {
                "items": 3,
                "words": 300,
                "votes": 15,
                "comments": 0,
                "by_kind": {"answers": 1, "articles": 1, "pins": 1},
            },
            "items": {
                "answers:test-low": stats_entry(
                    "answers", "test-low", "TABTEST-RANK-LOW", 1, deleted=True
                ),
                "articles:test-high": stats_entry(
                    "articles", "test-high", "TABTEST-RANK-HIGH", 9
                ),
                "pins:test-mid": stats_entry(
                    "pins", "test-mid", "TABTEST-RANK-MID", 5
                ),
            },
        }
    )
    public = build_site(tmp_path)
    ranking = read_page(public, "ranking")
    flat = re.sub(r"\s+", " ", ranking)

    high = flat.index("TABTEST-RANK-HIGH")
    mid = flat.index("TABTEST-RANK-MID")
    low = flat.index("TABTEST-RANK-LOW")
    assert high < mid < low
    assert "收录 3 篇" in flat
    assert "总字数 300" in flat
    assert "总赞 15" in flat
    assert 'href="/zhihu-archive/answers/test-low/"' in flat
    assert "rank-top" not in flat
    for kind in ("answers", "articles", "pins"):
        assert f'data-filter="{kind}"' in flat
        assert f'data-kind="{kind}"' in flat
    for mode in ("zhihu", "site", "time"):
        assert f'data-sort="{mode}"' in flat
    assert "data-voteup=" in flat
    assert "data-site-likes=" in flat
    assert "data-date=" in flat
    assert "已删除" in flat
    assert "gc.zgo.at" not in ranking


def test_goatcounter_loads_only_when_configured(tmp_path, temp_bundles, temp_stats):
    config = ROOT / "hugo.yml"
    backup = config.read_bytes()
    temp_bundles("answers", "_stats_gc", "TABTEST-GC-SINGLE", zhihu_id="gc")
    temp_stats(
        {
            "generated_at": "2026-01-01T00:00:00+00:00",
            "totals": {
                "items": 1,
                "words": 2,
                "votes": 1,
                "comments": 0,
                "by_kind": {"answers": 1, "articles": 0, "pins": 0},
            },
            "items": {
                "answers:gc": stats_entry("answers", "gc", "TABTEST-GC-SINGLE", 1, 2, 1)
            },
        }
    )
    try:
        config.write_text(
            backup.decode("utf-8").replace('goatcounter: ""', 'goatcounter: "tabtest"'),
            encoding="utf-8",
        )
        public = build_site(tmp_path)
        home = read_page(public)
        page = read_page(public, "answers", "_stats_gc")

        assert "tabtest.goatcounter.com/count" in home
        assert "gc.zgo.at/count.js" in home
        assert "站内浏览" in page
        assert "gc-views" in page
    finally:
        config.write_bytes(backup)


def test_site_likes_show_on_post_and_ranking(
    tmp_path, temp_bundles, temp_stats, temp_likes
):
    temp_bundles("answers", "_likes_test", "TABTEST-SITE-LIKES", zhihu_id="_likes_test")
    temp_stats(
        {
            "generated_at": "2026-01-01T00:00:00+00:00",
            "totals": {
                "items": 1,
                "words": 100,
                "votes": 7,
                "comments": 2,
                "by_kind": {"answers": 1, "articles": 0, "pins": 0},
            },
            "items": {
                "answers:_likes_test": stats_entry(
                    "answers", "_likes_test", "TABTEST-SITE-LIKES", 7, 100, 1, comments=2
                )
            },
        }
    )
    temp_likes(
        {
            "generated_at": "2026-01-01T00:00:00+00:00",
            "items": {"/zhihu-archive/answers/_likes_test/": {"likes": 4, "url": ""}},
        }
    )
    public = build_site(tmp_path)

    page = read_page(public, "answers", "_likes_test")
    assert "站内赞&nbsp;4" in page
    assert "giscus.app/client.js" in page

    ranking = re.sub(r"\s+", " ", read_page(public, "ranking"))
    assert "站内赞 4" in ranking


def test_about_page_has_common_links_and_contributions(tmp_path):
    public = build_site(tmp_path)
    about = read_page(public, "about")

    for needle in (
        "GitHub",
        "知乎",
        "Gmail",
        "QQ",
        "博客",
        "归档站",
        "博客源码",
        "归档站源码",
        "RSS",
        "GitHub 贡献",
    ):
        assert needle in about
    assert "github.com/visionjam/visionjam.github.io" in about
    assert "github.com/visionjam/zhihu-archive" in about
    assert "在 GitHub 查看贡献" in about


def test_single_page_shows_votes_words_and_reading_time(
    tmp_path, temp_bundles, temp_stats
):
    temp_bundles("answers", "_stats_single", "TABTEST-STATS-SINGLE", zhihu_id="single")
    temp_stats(
        {
            "generated_at": "2026-01-01T00:00:00+00:00",
            "totals": {
                "items": 1,
                "words": 1234,
                "votes": 7,
                "comments": 2,
                "by_kind": {"answers": 1, "articles": 0, "pins": 0},
            },
            "items": {
                "answers:single": stats_entry(
                    "answers", "single", "TABTEST-STATS-SINGLE", 7, 1234, 4, comments=2
                )
            },
        }
    )
    public = build_site(tmp_path)
    page = read_page(public, "answers", "_stats_single")

    assert "赞同&nbsp;7" in page
    assert "评论&nbsp;2" in page
    assert "1,234&nbsp;字" in page
    assert "约&nbsp;4&nbsp;分钟" in page
    assert "gc.zgo.at" not in page


def test_home_list_shows_words_and_reading_time(tmp_path, temp_bundles, temp_stats):
    temp_bundles(
        "answers",
        "_list_stats",
        "TABTEST-LIST-STATS",
        date=recent_date(),
        zhihu_id="list_stats",
    )
    temp_stats(
        {
            "generated_at": "2026-01-01T00:00:00+00:00",
            "totals": {
                "items": 1,
                "words": 9999,
                "votes": 0,
                "comments": 0,
                "by_kind": {"answers": 1, "articles": 0, "pins": 0},
            },
            "items": {
                "answers:list_stats": stats_entry(
                    "answers", "list_stats", "TABTEST-LIST-STATS", 0, 1234, 4
                )
            },
        }
    )
    public = build_site(tmp_path)
    home = read_page(public)

    assert "1,234 字 · 约 4 分钟" in home
    assert "9,999 字" in home

    single = read_page(public, "answers", "_list_stats")
    assert single.count("1,234") == 1


def test_single_page_shows_publish_and_edit_dates(tmp_path, temp_bundles):
    temp_bundles(
        "answers",
        "_dates_edited",
        "TABTEST-DATES-EDITED",
        date="2026-01-01",
        lastmod="2026-03-05",
        zhihu_id="dates_edited",
    )
    temp_bundles(
        "answers",
        "_dates_plain",
        "TABTEST-DATES-PLAIN",
        date="2026-01-01",
        zhihu_id="dates_plain",
    )
    public = build_site(tmp_path)

    edited = read_page(public, "answers", "_dates_edited")
    plain = read_page(public, "answers", "_dates_plain")
    home = read_page(public)

    assert "发布于 2026-01-01" in edited
    assert "最后编辑于 2026-03-05" in edited
    assert "发布于 2026-01-01" in plain
    assert "最后编辑于" not in plain
    assert "发布于" not in home


def test_katex_assets_exist():
    assert (ROOT / "static" / "katex" / "katex.min.css").exists()
    assert (ROOT / "static" / "katex" / "katex.min.js").exists()
    assert (ROOT / "static" / "katex" / "auto-render.min.js").exists()


def test_rss_excludes_undated_pages_and_has_last_build_date(tmp_path):
    public = build_site(tmp_path)
    rss = (public / "index.xml").read_text(encoding="utf-8")

    assert "<title>关于</title>" not in rss
    assert "0001-01-01" not in rss
    assert "<lastBuildDate>" in rss
    assert "<item>" in rss


def test_crosspost_canonical_and_notice(tmp_path, temp_bundles):
    bundle = temp_bundles(
        "articles",
        "_crosspost_test",
        "TABTEST-CROSSPOST",
        zhihu_id="_crosspost_test",
    )
    path = bundle / "index.md"
    text = path.read_text(encoding="utf-8")
    text = text.replace(
        'zhihu_id: "_crosspost_test"',
        'canonicalURL: "https://visionjam.github.io/android-guide/01-optimization-mindset-and-checkup/"\n'
        "ShowCanonicalLink: true\n"
        'zhihu_id: "_crosspost_test"',
    )
    path.write_text(text, encoding="utf-8")

    public = build_site(tmp_path)
    page = read_page(public, "articles", "_crosspost_test")

    assert (
        'rel="canonical" '
        'href="https://visionjam.github.io/android-guide/01-optimization-mindset-and-checkup/"'
        in page
    )
    assert "本文同时发布于博客" in page


def test_crosspost_notice_uses_blog_title(tmp_path, temp_bundles):
    bundle = temp_bundles(
        "articles",
        "_crosspost_title",
        "TABTEST-CROSSPOST-TITLE",
        zhihu_id="_crosspost_title",
    )
    path = bundle / "index.md"
    text = path.read_text(encoding="utf-8")
    text = text.replace(
        'zhihu_id: "_crosspost_title"',
        'canonicalURL: "https://visionjam.github.io/posts/example/"\n'
        "ShowCanonicalLink: true\n"
        'zhihu_id: "_crosspost_title"',
    )
    path.write_text(text, encoding="utf-8")

    data = ROOT / "data" / "crossposts.json"
    backup = data.read_bytes()
    data.write_text(
        json.dumps(
            {
                "_crosspost_title": {
                    "url": "https://visionjam.github.io/posts/example/",
                    "title": "归档标题",
                    "blog_title": "TABTEST-BLOG-TITLE",
                }
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    try:
        public = build_site(tmp_path)
        page = read_page(public, "articles", "_crosspost_title")
        assert "TABTEST-BLOG-TITLE" in page
        assert "本文同时发布于博客" in page
    finally:
        data.write_bytes(backup)


def test_footer_mentions_source(tmp_path):
    subprocess.run(
        [
            "hugo",
            "--source",
            str(ROOT),
            "--destination",
            str(tmp_path / "public"),
            "--quiet",
        ],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    html = (tmp_path / "public" / "index.html").read_text(encoding="utf-8")
    assert "内容来自知乎" in html
    assert "https://visionjam.github.io/" in html


def test_math_page_loads_local_katex(tmp_path):
    bundle = ROOT / "content" / "answers" / "_math_test"
    bundle.mkdir(parents=True)
    (bundle / "index.md").write_text(
        '---\ntitle: "数学测试"\ndate: 2026-01-01\nmath: true\n---\n\n$x^2$\n',
        encoding="utf-8",
    )
    try:
        subprocess.run(
            [
                "hugo",
                "--source",
                str(ROOT),
                "--destination",
                str(tmp_path / "public"),
                "--quiet",
            ],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        html = (tmp_path / "public" / "answers" / "_math_test" / "index.html").read_text(
            encoding="utf-8"
        )
        assert "katex/katex.min.css" in html
        assert "cdn.jsdelivr.net" not in html
    finally:
        shutil.rmtree(bundle, ignore_errors=True)


def test_home_has_five_content_tabs(tmp_path):
    public = build_site(tmp_path)
    home = read_page(public)

    nav = re.search(r'<nav class="type-tabs".*?</nav>', home, re.S)
    assert nav, "主页缺少分类标签栏"
    for label in ("主页", "全部", "回答", "文章", "想法"):
        assert f">{label}</a>" in nav.group(0)
    for href in (
        "/zhihu-archive/",
        "/zhihu-archive/all/",
        "/zhihu-archive/answers/",
        "/zhihu-archive/articles/",
        "/zhihu-archive/pins/",
    ):
        assert f'href="{href}"' in nav.group(0)

    assert (public / "all" / "index.html").exists()
    all_page = read_page(public, "all")
    assert 'aria-current="page"' in all_page


def test_home_excludes_pins_but_all_page_aggregates_every_type(tmp_path, temp_bundles):
    today = dt.date.fromisoformat(recent_date())
    temp_bundles("answers", "_tab_answer", "TABTEST-ANSWER-MARKER", today.isoformat())
    temp_bundles(
        "articles",
        "_tab_article",
        "TABTEST-ARTICLE-MARKER",
        (today - dt.timedelta(days=1)).isoformat(),
    )
    temp_bundles(
        "pins",
        "_tab_pin",
        "TABTEST-PIN-MARKER",
        (today - dt.timedelta(days=2)).isoformat(),
    )
    public = build_site(tmp_path)

    home = read_page(public)
    assert "TABTEST-ANSWER-MARKER" in home
    assert "TABTEST-ARTICLE-MARKER" in home
    assert "TABTEST-PIN-MARKER" not in home

    all_page = read_page(public, "all")
    for marker in (
        "TABTEST-ANSWER-MARKER",
        "TABTEST-ARTICLE-MARKER",
        "TABTEST-PIN-MARKER",
    ):
        assert marker in all_page


def test_home_caps_latest_at_twenty(tmp_path, temp_bundles):
    for i in range(21):
        day = 4 + i // 2
        hour = 12 if i % 2 else 0
        if i == 0:
            title = "TABTEST-OLDEST-MARKER"
        elif i == 20:
            title = "TABTEST-NEWEST-MARKER"
        else:
            title = f"TABTEST-LATEST-{i:02d}"
        temp_bundles(
            "answers",
            f"_tab_limit_{i:02d}",
            title,
            f"2026-10-{day:02d}T{hour:02d}:00:00+08:00",
        )

    public = build_site(tmp_path)
    home = read_page(public)

    assert home.count('class="post-entry"') == 20
    assert "TABTEST-NEWEST-MARKER" in home
    assert "TABTEST-OLDEST-MARKER" not in home
    assert "page/2" not in home
    assert 'href="/zhihu-archive/all/"' in home
    assert "查看全部内容" in home

    all_pages = "\n".join(
        page.read_text(encoding="utf-8")
        for page in (public / "all").rglob("*.html")
    )
    assert "TABTEST-OLDEST-MARKER" in all_pages


def test_home_shows_pinned_items_before_latest(tmp_path):
    data = ROOT / "data" / "pinned.yml"
    backup = data.read_bytes() if data.exists() else None
    data.parent.mkdir(parents=True, exist_ok=True)
    data.write_text(
        "items:\n"
        '  - title: "TABTEST-PINNED-TITLE"\n'
        '    url: "https://example.com/tabtest"\n'
        '    description: "TABTEST-PINNED-DESC"\n',
        encoding="utf-8",
    )
    try:
        public = build_site(tmp_path)
        home = read_page(public)
        assert "TABTEST-PINNED-TITLE" in home
        assert "TABTEST-PINNED-DESC" in home
        assert "https://example.com/tabtest" in home
        assert home.index("TABTEST-PINNED-TITLE") < home.index(
            '<h2 class="home-section-title">最新</h2>'
        )
    finally:
        if backup is None:
            data.unlink()
        else:
            data.write_bytes(backup)


def test_all_page_is_not_listed_in_archive_or_search_index(tmp_path):
    public = build_site(tmp_path)
    assert (public / "all" / "index.html").exists()

    archives = read_page(public, "archives")
    assert "/all/" not in archives

    search_index = (public / "index.json").read_text(encoding="utf-8")
    assert "/all/" not in search_index


def test_stats_page_and_entry_links(tmp_path):
    public = build_site(tmp_path)
    stats = read_page(public, "stats")
    home = read_page(public)
    ranking = read_page(public, "ranking")

    for needle in ("发文频率", "更新热力图", "写作节奏", "最近更新", "年度回顾"):
        assert needle in stats
    assert "stats-cell" in stats
    assert 'href="/zhihu-archive/stats/"' in home
    assert 'href="/zhihu-archive/ranking/"' in home
    assert 'href="/zhihu-archive/stats/"' in ranking
    assert 'href="/zhihu-archive/ranking/"' in stats


def test_stats_page_defaults_to_zhihu(tmp_path, temp_output_stats):
    temp_output_stats(STATS_FIXTURE)
    public = build_site(tmp_path)
    html = read_page(public, "stats")

    assert 'data-stats-default="zhihu"' in html
    zhihu_tag = re.search(
        r'<section[^>]*data-stats-panel="zhihu"[^>]*>', html
    ).group(0)
    blog_tag = re.search(
        r'<section[^>]*data-stats-panel="blog"[^>]*>', html
    ).group(0)
    assert "hidden" not in zhihu_tag
    assert "hidden" in blog_tag


def test_stats_all_view_dedupes_and_keeps_engagement(tmp_path, temp_output_stats):
    temp_output_stats(STATS_FIXTURE)
    public = build_site(tmp_path)
    html = read_page(public, "stats")

    all_panel = re.search(
        r'data-stats-panel="all"(.*?)data-stats-panel="blog"', html, re.S
    ).group(1)
    zhihu_panel = re.search(r'data-stats-panel="zhihu"(.*)', html, re.S).group(1)
    assert "<dt>收录</dt><dd>2 篇</dd>" in all_panel
    assert "<dt>总字数</dt><dd>800</dd>" in all_panel
    assert "<dt>知乎赞</dt><dd>12</dd>" in all_panel
    assert "跨站重复 1 篇已合并" in all_panel
    assert "ZHIHU-C" not in all_panel
    assert "<dt>收录</dt><dd>2 篇</dd>" in zhihu_panel
    assert "ZHIHU-C" in zhihu_panel


def test_stats_zhihu_site_likes_uses_archived_path(
    tmp_path, temp_output_stats, temp_likes
):
    temp_output_stats(STATS_FIXTURE)
    temp_likes({"items": {"/zhihu-archive/answers/z1/": {"likes": 6}}})
    public = build_site(tmp_path)
    html = read_page(public, "stats")

    zhihu_panel = re.search(r'data-stats-panel="zhihu"(.*)', html, re.S).group(1)
    assert "<dt>站内赞</dt><dd>6</dd>" in zhihu_panel


def test_stats_page_survives_missing_snapshot(tmp_path, temp_output_stats):
    temp_output_stats(None)
    public = build_site(tmp_path)
    html = read_page(public, "stats")

    assert 'data-stats-panel="zhihu"' in html
    assert "暂无发布记录" in html


def test_header_more_menu_groups_secondary_links(tmp_path):
    public = build_site(tmp_path)
    home = read_page(public)
    about = read_page(public, "about")

    more = re.search(r'<details class="menu-more-panel">.*?</details>', home, re.S)
    assert more
    panel = more.group(0)
    for path in (
        "zhihu-archive/ranking/",
        "zhihu-archive/stats/",
        "zhihu-archive/about/",
        "https://visionjam.github.io/",
    ):
        assert re.search(rf'href="[^"]*{re.escape(path)}"', panel)

    primary = home[
        home.index('<ul id="menu" class="menu">') : home.index(
            '<li class="menu-more">'
        )
    ]
    for path in ("ranking/", "stats/", "about/"):
        assert path not in primary

    assert 'class="menu-more-toggle active"' in about