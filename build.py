#!/usr/bin/env python3
"""GitHub 今日热点 · 静态构建脚本

零框架：读取 source_editions/*.json（真实刊物），裁剪展示字段后
在构建期渲染为纯静态多页 HTML，数据只序列化一次、无 RSC 双份载荷。
排版复用 MVP.css（MIT，classless 语义化基础层）+ 薄自定义层。
"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from freshness import collection_time, render_freshness

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "source_editions"
DIST = ROOT / "dist"
# 默认取当前 UTC 时间计算刊龄；需要可复现构建时可用 BUILD_DAY=2026-12-08T00:00:00Z 覆盖
BUILD_DAY = (
    datetime.fromisoformat(os.environ["BUILD_DAY"].replace("Z", "+00:00"))
    if os.environ.get("BUILD_DAY")
    else datetime.now(timezone.utc)
)

GROWTH_LABEL = {"snapshot": "快照", "github-trending": "Trending"}


def esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def compact_number(value: int | None) -> str:
    if not isinstance(value, (int, float)):
        return "—"
    if value >= 1_000_000:
        return f"{value / 1_000_000:.2f}".rstrip("0").rstrip(".") + "M"
    if value >= 1000:
        return f"{value / 1000:.1f}".rstrip("0").rstrip(".") + "k"
    return str(int(value))


def split_repo(url: str, fallback_name: str) -> tuple[str, str]:
    path = urlparse(url).path.strip("/")
    parts = path.split("/")
    if len(parts) >= 2:
        return parts[0], parts[1]
    owner, _, repo = fallback_name.partition("/")
    return owner, repo or fallback_name


def trim_project(p: dict) -> dict:
    owner, repo = split_repo(p.get("githubUrl", ""), p.get("name", ""))
    # 去掉英文描述尾部的 Discord/链接等噪声，只留一句话介绍
    desc = re.sub(r"\s+(Discord|Website|Homepage)\s*[:：]\s*https?://\S+", "",
                  p.get("description") or "").strip()
    return {
        "name": p.get("name", f"{owner}/{repo}"),
        "url": p.get("githubUrl", ""),
        "owner": owner,
        "avatar": f"https://github.com/{owner}.png?s=64",
        # 中文译文优先；无译文时回退英文 description，再不行用仓库名
        "plainSummary": p.get("plainSummary") or p.get("descriptionZh") or desc or p.get("name", ""),
        "descriptionZh": p.get("descriptionZh", ""),
        "descriptionEn": desc,
        "introduction": p.get("introduction", ""),
        "whyToday": p.get("whyToday", ""),
        "audience": p.get("audience", ""),
        "tags": p.get("editorialTags", [])[:2],
        # 保留完整 topics 供趋势页分类，展示标签仍只取前两个
        "topics": p.get("topics", p.get("editorialTags", [])),
        "stars": p.get("stars"),
        "recentGrowth": p.get("recentGrowth"),
        "growthSource": p.get("growthSource", ""),
        "language": p.get("language") or "—",
    }


def trim_edition(e: dict) -> dict:
    statuses = e.get("sourceStatus", [])
    degraded_sources = [s for s in statuses if s.get("status") == "degraded"]
    published = datetime.fromisoformat(e["publishedAt"].replace("Z", "+00:00")) if e.get("publishedAt") else None
    age_days = (BUILD_DAY - published).days if published else None
    return {
        "date": e["date"],
        "issue": e.get("issue"),
        "title": e.get("title", ""),
        "summary": e.get("summary", ""),
        "mode": e.get("mode", "live"),
        "notice": e.get("notice", ""),
        "degraded": bool(e.get("metadata", {}).get("degraded")) or bool(degraded_sources),
        "degradedMessages": [s.get("message", "") for s in degraded_sources if s.get("message")],
        "collectedAt": collection_time(e),
        "ageDays": age_days,
        "pipelineStats": e.get("pipelineStats", {}),
        "projects": [trim_project(p) for p in e.get("projects", [])],
    }


def render_note(ed: dict) -> str:
    blocks = []
    if ed["mode"] == "demo":
        blocks.append(
            '<aside class="note note-demo"><b>演示刊</b>'
            f"<span>{esc(ed['notice'] or '历史演示内容，不代表当日实时排名。')}</span></aside>"
        )
    if ed["degraded"]:
        full_msg = "；".join(ed["degradedMessages"]) or "部分数据源降级，增长字段可能不完整。"
        short_msg = full_msg.split("；")[0]
        blocks.append(
            f'<aside class="note note-warn" title="{esc(full_msg)}">'
            f"<b>数据源降级</b><span>{esc(short_msg)}</span></aside>"
        )
    return "".join(blocks)


def render_card(p: dict, index: int) -> str:
    growth = p["recentGrowth"]
    growth_li = (
        f'<li class="growth" title="增长来源：{esc(GROWTH_LABEL.get(p["growthSource"], p["growthSource"]))}">'
        f"▲ +{compact_number(growth)}</li>"
        if isinstance(growth, int) and growth > 0 else ""
    )
    initial = esc(p["owner"][0].upper()) if p["owner"] else "?"
    tags = "".join(f"<span>{esc(t)}</span>" for t in p["tags"])
    # 双语：中文译文为主，英文原文保留为副行；无译文时只展示一行，避免重复
    if p["descriptionZh"] and p["descriptionEn"]:
        summary_html = (
            f'<p class="line">{esc(p["descriptionZh"])}</p>'
            f'<p class="line-en" lang="en">{esc(p["descriptionEn"])}</p>'
        )
    else:
        summary_html = f'<p class="line">{esc(p["plainSummary"])}</p>'
    # 长文不占版面：介绍与入选理由收进 hover 提示，筛选关键词仍包含它们
    long_text = "；".join(x for x in (p["introduction"], p["whyToday"]) if x)
    keywords = " ".join(x for x in (p["name"], p["plainSummary"], p["language"], p["audience"],
                                    *p["tags"], p["introduction"], p["whyToday"]) if x).lower()
    return f"""
<article class="card glass-card" data-keywords="{esc(keywords)}" title="{esc(long_text)}">
  <header>
    <span class="rank">{index:02d}</span>
    <span class="avatar-wrap">
      <span class="avatar-letter" aria-hidden="true">{initial}</span>
      <img class="avatar" src="{esc(p['avatar'])}" alt="" loading="lazy" width="36" height="36"
           onerror="this.style.display='none'">
    </span>
    <h2><a href="{esc(p['url'])}" target="_blank" rel="noopener noreferrer">{esc(p['name'])}</a></h2>
  </header>
  {summary_html}
  <footer>
    <ul class="meta">
      <li>{esc(p['language'])}</li>
      <li>★ {compact_number(p['stars'])}</li>
      {growth_li}
    </ul>
    <p class="sub"><span class="tags">{tags}</span></p>
  </footer>
</article>"""


DONUT_COLORS = ["#b8442b", "#d98266", "#e3b378", "#8fa98c", "#7d94b5", "#a98fb0", "#c9a06b", "#95a58c"]


def classify_project(p: dict) -> str:
    """按 topics/名称/描述关键词把项目归入固定类型，规则顺序即优先级。"""
    tokens = set(re.findall(r"[a-z0-9]+", " ".join(
        [p.get("name", ""), p.get("language", ""), " ".join(p.get("tags", [])),
         " ".join(p.get("topics", [])),
         p.get("descriptionEn", ""), p.get("plainSummary", "")]
    ).lower()))
    if tokens & {"crawler", "crawl", "scraping", "scrape", "etl"}:
        return "数据与采集"
    if tokens & {"clash", "proxy", "vpn", "network", "infra", "devops", "kubernetes", "docker"}:
        return "网络与基础设施"
    ai_tokens = {"ai", "agent", "agents", "agentic", "llm", "gpt", "claude", "chatgpt", "copilot",
                 "rag", "ollama", "deepseek", "gemma", "qwen", "glm", "kimi", "prompt", "prompts", "model"}
    ai_hits = tokens & ai_tokens
    # 纯 skills 仓库（只有 agents 一个弱信号且带 skills）归入开发者工具
    if ai_hits and not (ai_hits <= {"agents"} and "skills" in tokens):
        if not (tokens & {"museum", "exhibit"}):
            return "AI 与智能体"
    if tokens & {"skills", "coding", "cli", "framework", "sdlc", "ide", "sdk", "developer", "engineer", "reverse"}:
        return "开发者工具"
    return "其他"


def render_bars(rows: list[tuple[str, int, str]], unit: str = "") -> str:
    """横向条形排行：rows 为 (标签, 数值, 可选链接)，已按数值降序。"""
    if not rows:
        return '<p class="empty">暂无数据</p>'
    peak = max(v for _, v, _ in rows) or 1
    out = ['<div class="bars">']
    for label, value, link in rows:
        width = max(round(value / peak * 100, 1), 2)
        name = f'<a href="{esc(link)}" target="_blank" rel="noopener noreferrer">{esc(label)}</a>' if link else esc(label)
        out.append(
            f'<div class="bar-row"><span class="bar-label">{name}</span>'
            f'<span class="bar-track"><span class="bar-fill" style="width:{width}%"></span></span>'
            f'<span class="bar-value">{compact_number(value)}{unit}</span></div>'
        )
    out.append("</div>")
    return "".join(out)


def render_donut(counts: dict[str, int]) -> str:
    """语言分布环形图，纯 SVG stroke-dasharray 拼接，零依赖。"""
    total = sum(counts.values()) or 1
    radius, circ = 70, 2 * 3.14159265 * 70
    offset, segments = 0.0, []
    for i, (name, count) in enumerate(counts.items()):
        length = circ * count / total
        color = DONUT_COLORS[i % len(DONUT_COLORS)]
        segments.append(
            f'<circle r="{radius}" cx="90" cy="90" fill="none" stroke="{color}" stroke-width="26" '
            f'stroke-dasharray="{length:.2f} {circ - length:.2f}" stroke-dashoffset="{-offset:.2f}"/>'
        )
        offset += length
    legend = "".join(
        f'<li><i style="background:{DONUT_COLORS[i % len(DONUT_COLORS)]}"></i>{esc(name)}<b>{count}</b></li>'
        for i, (name, count) in enumerate(counts.items())
    )
    return (
        '<div class="donut-wrap"><svg viewBox="0 0 180 180" class="donut" role="img" aria-label="语言分布">'
        f'<g transform="rotate(-90 90 90)">{"".join(segments)}</g>'
        f'<text x="90" y="86" text-anchor="middle" class="donut-num">{total}</text>'
        '<text x="90" y="106" text-anchor="middle" class="donut-cap">项目</text></svg>'
        f'<ul class="donut-legend">{legend}</ul></div>'
    )


def render_trends(editions: list[dict], all_dates: list[str]) -> str:
    latest = editions[-1]
    projects = latest["projects"]
    depth = ""

    cat_counter: dict[str, int] = {}
    lang_counter: dict[str, int] = {}
    for p in projects:
        cat = classify_project(p)
        p["category"] = cat
        cat_counter[cat] = cat_counter.get(cat, 0) + 1
        lang = p["language"] if p["language"] != "—" else "未标注"
        lang_counter[lang] = lang_counter.get(lang, 0) + 1

    cats = sorted(cat_counter.items(), key=lambda kv: kv[1], reverse=True)
    langs = dict(sorted(lang_counter.items(), key=lambda kv: kv[1], reverse=True))
    star_rows = sorted(
        ((p["name"], p["stars"], p["url"]) for p in projects), key=lambda x: x[1], reverse=True
    )[:10]
    growth_rows = sorted(
        ((p["name"], p["recentGrowth"], p["url"]) for p in projects
         if isinstance(p["recentGrowth"], int) and p["recentGrowth"] > 0),
        key=lambda x: x[1], reverse=True,
    )[:5]
    total_stars = sum(p["stars"] for p in projects if isinstance(p["stars"], int))
    kpis = [
        (str(len(projects)), "入选项目"),
        (compact_number(total_stars), "合计星标"),
        (str(len(lang_counter)), "编程语言"),
        (str(len(cat_counter)), "项目类型"),
    ]
    kpi_html = "".join(
        f'<div class="kpi glass-card"><b>{esc(v)}</b><span>{esc(k)}</span></div>' for v, k in kpis
    )

    # 跨期趋势：随刊物积累自动变长，单期时也能正常展示
    edition_rows = []
    for ed in editions:
        avg = round(sum(
            p["stars"] for p in ed["projects"] if isinstance(p["stars"], int)
        ) / max(len(ed["projects"]), 1))
        edition_rows.append((f'{ed["date"]}（第 {ed["issue"]} 期）', avg, ""))
    growth_html = (
        f'<section class="panel glass-card"><h2>周期增长榜</h2>{render_bars(growth_rows)}</section>'
        if growth_rows else ""
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>热点趋势 · GitHub 今日热点</title>
<meta name="description" content="GitHub 今日热点的项目类型、语言、星标与增长趋势可视化">
<link rel="stylesheet" href="assets/vendor/mvp.css">
<link rel="stylesheet" href="assets/vendor/glass-ui.css">
<link rel="stylesheet" href="assets/style.css">
</head>
<body>
<div class="bg" aria-hidden="true">
  <span class="blob blob-1"></span><span class="blob blob-2"></span>
  <span class="blob blob-3"></span><span class="blob blob-4"></span>
</div>
<main class="page">
  {render_nav(depth, all_dates, None, True)}
  <header class="hero">
    <p class="hero-meta"><small>数据截至 {esc(latest['date'])} · 第 {latest['issue']} 期</small></p>
    <h1>热点趋势</h1>
  </header>

  {render_freshness(latest, now=BUILD_DAY)}
  <section class="kpi-row">{kpi_html}</section>

  <div class="trends-grid">
    <section class="panel glass-card">
      <h2>项目类型分类</h2>
      {render_bars([(k, v, "") for k, v in cats])}
    </section>
    <section class="panel glass-card">
      <h2>编程语言分布</h2>
      {render_donut(langs)}
    </section>
    <section class="panel glass-card">
      <h2>星标 Top 10</h2>
      {render_bars(star_rows)}
    </section>
    {growth_html}
    <section class="panel glass-card">
      <h2>各期平均星标</h2>
      {render_bars(edition_rows)}
    </section>
  </div>

  <footer class="footer">
    全部图表由构建期数据生成，无前端图表库、无额外请求 · GitHub 今日热点
  </footer>
</main>
<script src="assets/freshness.js" defer></script>
</body>
</html>"""


def render_nav(depth: str, all_dates: list[str], active_date: str | None, trends_active: bool) -> str:
    nav_items = []
    for d in sorted(all_dates, reverse=True):
        cls = ' class="active"' if d == active_date else ""
        nav_items.append(f'<li><a{cls} href="{depth}archive/{d}.html">{d[5:]}</a></li>')
    trends_cls = ' class="active"' if trends_active else ""
    return f"""  <nav class="glass-panel topnav">
    <a class="brand" href="{depth}index.html">GitHub 今日热点 <em>TRENDING</em></a>
    <ul>
      <li><a{trends_cls} href="{depth}trends.html">趋势</a></li>
      {''.join(nav_items)}
    </ul>
  </nav>"""


def render_page(ed: dict, all_dates: list[str], is_home: bool) -> str:
    depth = "" if is_home else "../"
    age = ed["ageDays"]
    stale = isinstance(age, int) and age > 14
    stats = ed["pipelineStats"]
    detail_parts = []
    if isinstance(age, int):
        detail_parts.append(f"发布于 {age} 天前")
    if stats:
        detail_parts.append(
            f'{stats.get("rawCandidateCount", "—")} 个候选 → 入选 {stats.get("selectedCount", len(ed["projects"]))} 项'
        )
    meta_title = esc("；".join(detail_parts))
    stale_badge = '<span class="stale">非当日数据</span>' if stale else ""
    cards = "".join(render_card(p, i) for i, p in enumerate(ed["projects"], 1))
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(ed['title'])} · GitHub 今日热点</title>
<meta name="description" content="{esc(ed['summary'])}">
<link rel="stylesheet" href="{depth}assets/vendor/mvp.css">
<link rel="stylesheet" href="{depth}assets/vendor/glass-ui.css">
<link rel="stylesheet" href="{depth}assets/style.css">
</head>
<body>
<div class="bg" aria-hidden="true">
  <span class="blob blob-1"></span>
  <span class="blob blob-2"></span>
  <span class="blob blob-3"></span>
  <span class="blob blob-4"></span>
</div>
<main class="page">
{render_nav(depth, all_dates, ed["date"], False)}

  <header class="hero">
    <p class="hero-meta" title="{meta_title}"><small>第 {ed['issue']} 期 · {esc(ed['date'])}</small>{stale_badge}</p>
    <h1>{esc(ed['title'])}</h1>
  </header>

  {render_freshness(ed, archived=ed['date'] != max(all_dates), now=BUILD_DAY)}
  {render_note(ed)}

  <form class="toolbar glass-panel" onsubmit="return false">
    <input id="filter" class="glass-input" type="search" placeholder="筛选项目名、语言或标签" aria-label="筛选项目">
    <small id="count">{len(ed['projects'])} 个项目</small>
  </form>

  <section class="grid" id="grid">{cards}</section>
  <p id="empty" class="empty" hidden>没有匹配的项目，换个关键词试试。</p>

  <footer class="footer">
    事实字段来自 GitHub 官方 Search / Trending 数据 · GitHub 今日热点 · 基于 MVP.css（MIT）的零框架静态构建
  </footer>
</main>
<script src="{depth}assets/freshness.js" defer></script>
<script src="{depth}assets/app.js" defer></script>
</body>
</html>"""


def main() -> None:
    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "archive").mkdir(parents=True)
    (DIST / "assets" / "vendor").mkdir(parents=True)

    editions = []
    for f in sorted(SRC.glob("*.json")):
        editions.append(trim_edition(json.loads(f.read_text(encoding="utf-8"))))
    editions.sort(key=lambda e: e["date"])
    dates = [e["date"] for e in editions]
    latest = editions[-1]

    for ed in editions:
        # 归档页位于 archive/ 子目录，必须用 ../ 深度单独渲染，不能直接复制首页 HTML
        archive_html = render_page(ed, dates, is_home=False)
        (DIST / "archive" / f"{ed['date']}.html").write_text(archive_html, encoding="utf-8")
        if ed["date"] == latest["date"]:
            (DIST / "index.html").write_text(
                render_page(ed, dates, is_home=True), encoding="utf-8"
            )

    (DIST / "trends.html").write_text(render_trends(editions, dates), encoding="utf-8")

    shutil.copy(ROOT / "assets" / "vendor" / "mvp.css", DIST / "assets" / "vendor" / "mvp.css")
    shutil.copy(ROOT / "assets" / "vendor" / "glass-ui.css", DIST / "assets" / "vendor" / "glass-ui.css")
    shutil.copy(ROOT / "assets" / "style.css", DIST / "assets" / "style.css")
    shutil.copy(ROOT / "assets" / "freshness.js", DIST / "assets" / "freshness.js")
    shutil.copy(ROOT / "assets" / "app.js", DIST / "assets" / "app.js")
    print(json.dumps({"built": dates, "latest": latest["date"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
