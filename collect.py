#!/usr/bin/env python3
"""GitHub 今日热点 · 采集与截断（零第三方依赖，仅标准库）

一条命令完成：GitHub Search + Trending 采集 → 规范化去重 → 星标快照增速
→ 程序评分 → 截断到 TARGET_COUNT → 写出 build.py 可直接消费的刊物 JSON。

可信边界：只采事实字段，不调用任何模型；自动化刊物的中文长文案留空，
build.py 会自动回退到仓库官方 description。任一来源失败只降级、不阻塞出刊，
降级状态原样写进 sourceStatus，由前端显式透出。

环境变量：
  GITHUB_TOKEN   强烈建议配置；匿名 Search 仅 10 次/分钟、core API 60 次/小时
  TARGET_COUNT   截断后入选数量，默认 15
  FORCE=1        当天刊物已存在时覆盖重写
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EDITIONS = ROOT / "source_editions"
SNAPSHOTS = ROOT / "snapshots"

TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
TARGET_COUNT = int(os.environ.get("TARGET_COUNT", "15"))
# 翻译走任意 OpenAI 兼容网关；未配置 LLM_MODEL 时整步跳过，只保留英文原文
LLM_MODEL = os.environ.get("LLM_MODEL", "")
LLM_BASE = os.environ.get("OPENAI_BASE_URL", "").rstrip("/")
LLM_KEY = os.environ.get("OPENAI_API_KEY", "")
API = "https://api.github.com"
USER_AGENT = "github-today-hot-collector"
TRENDING_URL = "https://github.com/trending?since=daily"


def http_get(url: str, accept: str = "application/vnd.github+json") -> tuple[int, bytes]:
    headers = {"User-Agent": USER_AGENT, "Accept": accept}
    if TOKEN and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def translate_descriptions(texts: list[str]) -> tuple[list[str], dict]:
    """批量把英文仓库描述翻译成简体中文（OpenAI 兼容 chat/completions）。

    返回（译文列表、状态记录）。未配置网关或调用失败时译文为空串，
    前端自动只展示英文，绝不阻塞出刊。
    """
    placeholder = ["" for _ in texts]
    if not texts:
        return placeholder, {"source": "llm-translate", "status": "skipped",
                             "message": "无待翻译文本"}
    if not (LLM_MODEL and LLM_BASE and LLM_KEY):
        return placeholder, {"source": "llm-translate", "status": "skipped",
                             "message": "未配置 LLM_MODEL/OPENAI_BASE_URL/OPENAI_API_KEY，跳过中文翻译"}

    url = f"{LLM_BASE}/chat/completions"
    results: list[str] = []
    for start in range(0, len(texts), 10):
        batch = texts[start:start + 10]
        payload = {
            "model": LLM_MODEL,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": (
                    "你是技术翻译。把用户给出的 GitHub 项目英文描述翻译成简体中文，"
                    "技术名词、产品名、模型名保持英文不译，译文简洁不超过 50 个汉字。"
                    "只输出 JSON：{\"zh\": [译文...]}，数组顺序与输入一致，禁止添加其他内容。"
                )},
                {"role": "user", "content": json.dumps(batch, ensure_ascii=False)},
            ],
        }
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {LLM_KEY}", "Content-Type": "application/json",
                     "User-Agent": USER_AGENT},
        )
        ok = False
        for _ in range(2):  # 失败重试一次
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    data = json.loads(resp.read())
                content = data["choices"][0]["message"]["content"]
                zh = json.loads(content).get("zh", [])
                if len(zh) == len(batch):
                    results.extend(str(x).strip() for x in zh)
                    ok = True
                    break
            except (urllib.error.URLError, KeyError, json.JSONDecodeError, TimeoutError):
                continue
        if not ok:
            results.extend("" for _ in batch)

    translated = sum(1 for x in results if x)
    status = "ok" if translated == len(texts) else "degraded"
    return results, {
        "source": "llm-translate", "status": status, "fetchedAt": iso_z(utc_now()),
        "message": f"{translated}/{len(texts)} 条描述翻译成功（模型 {LLM_MODEL}）",
    }


def iso_z(dt: datetime) -> str:
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def search_queries(now: datetime) -> list[str]:
    """3 个查询覆盖：新仓、活跃成熟仓、近 30 天上升仓；与原方案同量级（≤150 条）。"""
    d7 = (now - timedelta(days=7)).date().isoformat()
    d30 = (now - timedelta(days=30)).date().isoformat()
    d3 = (now - timedelta(days=3)).date().isoformat()
    return [
        f"created:>={d7} stars:>=5",
        f"pushed:>={d3} stars:>=100",
        f"created:>={d30} stars:>=50",
    ]


def normalize(item: dict, source: str) -> dict:
    return {
        "name": item["full_name"],
        "githubUrl": item["html_url"],
        "description": item.get("description") or "",
        "stars": item.get("stargazers_count", 0),
        "forks": item.get("forks_count", 0),
        "language": item.get("language") or "",
        "topics": (item.get("topics") or [])[:5],
        "createdAt": item.get("created_at"),
        "updatedAt": item.get("updated_at"),
        "pushedAt": item.get("pushed_at"),
        "sources": [source],
    }


def collect_search(now: datetime) -> tuple[list[dict], list[dict], dict]:
    """返回（候选列表、sourceStatus 明细、统计）。"""
    raw_records: list[dict] = []
    statuses: list[dict] = []
    candidates: dict[str, dict] = {}
    ok_queries = 0
    for q in search_queries(now):
        url = f"{API}/search/repositories?q={urllib.parse.quote(q)}&sort=stars&order=desc&per_page=50"
        status, body = http_get(url)
        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            payload = {}
        count = len(payload.get("items", [])) if status == 200 else 0
        raw_records.append({"query": q, "status": status, "count": count})
        if status == 200:
            ok_queries += 1
            for item in payload["items"]:
                p = normalize(item, "github-search")
                if p["name"] in candidates:
                    continue
                candidates[p["name"]] = p
        else:
            msg = payload.get("message", f"HTTP {status}")
            statuses.append({
                "source": "github-search",
                "status": "degraded",
                "fetchedAt": iso_z(now),
                "message": f"查询失败：{q}（{msg}）",
            })
    head = {
        "source": "github-search",
        "status": "ok" if ok_queries else "degraded",
        "fetchedAt": iso_z(now),
        "message": (
            f"{ok_queries}/3 个查询成功，读取 {sum(r['count'] for r in raw_records)} 条；"
            + ("已使用 GITHUB_TOKEN 提额" if TOKEN else "匿名 Search 仅 10 次/分钟，建议配置 GITHUB_TOKEN")
        ),
        "rawCount": sum(r["count"] for r in raw_records),
        "normalizedCount": len(candidates),
        "raw": raw_records,
    }
    return list(candidates.values()), [head, *statuses], head


def collect_trending(now: datetime) -> tuple[set[str], dict]:
    """抓 Trending HTML，正则提取 owner/repo；失败只降级，不阻塞。"""
    status, body = http_get(TRENDING_URL, accept="text/html")
    if status != 200:
        return set(), {
            "source": "github-trending",
            "status": "degraded",
            "fetchedAt": iso_z(now),
            "message": f"Trending 页面请求失败（HTTP {status}），本次仅使用 Search 候选",
        }
    html = body.decode("utf-8", errors="ignore")
    names = set(re.findall(r'href="/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/stargazers"', html))
    return names, {
        "source": "github-trending",
        "status": "ok",
        "fetchedAt": iso_z(now),
        "message": f"Trending daily 解析出 {len(names)} 个仓库",
        "rawCount": len(names),
        "normalizedCount": len(names),
    }


def load_previous_snapshot(today: str) -> dict[str, int]:
    """取今天之前最新的一份星标快照，用于计算周期增长。"""
    files = sorted(p for p in SNAPSHOTS.glob("*.json") if p.stem < today)
    if not files:
        return {}
    return json.loads(files[-1].read_text(encoding="utf-8"))


def score_project(p: dict, prev_stars: dict, trending: set[str], now: datetime) -> tuple[float, dict]:
    stars = p["stars"]
    created = datetime.fromisoformat(p["createdAt"].replace("Z", "+00:00")) if p.get("createdAt") else now
    pushed = datetime.fromisoformat(p["pushedAt"].replace("Z", "+00:00")) if p.get("pushedAt") else now
    age_days = max((now - created).days, 1)

    s_velocity = min(stars / age_days / 4, 30)                 # 日均 120 星拿满
    s_stars = min(math.sqrt(stars) / 1.5, 20)                  # 900 星拿满
    push_age = (now - pushed).days
    s_fresh = 15 if push_age <= 1 else 10 if push_age <= 3 else 5 if push_age <= 7 else 0
    s_cross = 12 if p["name"] in trending else 0

    growth = None
    if p["name"] in prev_stars:
        delta = stars - prev_stars[p["name"]]
        growth = delta if delta > 0 else None
    s_growth = min(growth / 50, 25) if growth is not None else 0

    total = round(s_velocity + s_stars + s_fresh + s_cross + s_growth, 1)
    signals = []
    if growth is not None:
        signals.append(f"快照实增 +{growth}")
    signals.append(f"新仓约 {round(stars / age_days)} stars/day")
    if push_age <= 1:
        signals.append("1 天内有更新")
    return total, {"snapshotGrowth": s_growth, "freshness": s_fresh, "crossSource": s_cross,
                   "total": total, "signals": signals}, growth


def build_project(p: dict, score: dict, growth: int | None, description_zh: str = "") -> dict:
    why = ""
    if growth is not None:
        why = f"快照周期内新增 {growth} 星，热度仍在上升。"
    elif p.get("pushedAt"):
        pushed = datetime.fromisoformat(p["pushedAt"].replace("Z", "+00:00"))
        if (utc_now() - pushed).days <= 1:
            why = "近 24 小时有更新，维护活跃。"
    return {
        "name": p["name"],
        "githubUrl": p["githubUrl"],
        "canonicalUrl": p["githubUrl"],
        "description": p["description"],
        "descriptionZh": description_zh,
        "stars": p["stars"],
        "forks": p["forks"],
        "recentGrowth": growth,
        "growthSource": "snapshot" if growth is not None else "",
        "language": p["language"] or "—",
        "topics": p["topics"],
        "createdAt": p.get("createdAt"),
        "updatedAt": p.get("updatedAt"),
        "pushedAt": p.get("pushedAt"),
        "sources": p["sources"],
        "score": score,
        # 自动化刊物不调用模型：中文长文案留空，标签直接取官方 topics
        "plainSummary": "",
        "introduction": "",
        "whyToday": why,
        "audience": "",
        "editorialTags": p["topics"][:2],
    }


def translate_with_cache(texts: list[str]) -> tuple[list[str], dict]:
    """原文相同才复用历史译文；新增或变更描述仍走配置的翻译接口。"""
    cache = {}
    for path in sorted(EDITIONS.glob("*.json")):
        for project in json.loads(path.read_text(encoding="utf-8")).get("projects", []):
            if project.get("description") and project.get("descriptionZh"):
                cache[project["description"]] = project["descriptionZh"]
    missing = list(dict.fromkeys(text for text in texts if text and text not in cache))
    translated, status = translate_descriptions(missing)
    cache.update({text: zh for text, zh in zip(missing, translated) if zh})
    result = [cache.get(text, "") for text in texts]
    count = sum(bool(zh) for zh in result)
    return result, {
        "source": "llm-translate", "status": "ok" if count == len(texts) else "degraded",
        "fetchedAt": iso_z(utc_now()),
        "message": f"中文覆盖 {count}/{len(texts)} 条（原文一致时复用历史译文）；{status['message']}",
    }


def main() -> int:
    if not 1 <= TARGET_COUNT <= 50:
        print("TARGET_COUNT 必须在 1–50 之间。", file=sys.stderr)
        return 1
    now = utc_now()
    today = now.date().isoformat()
    out_path = EDITIONS / f"{today}.json"
    if out_path.exists() and os.environ.get("FORCE") != "1":
        print(json.dumps({"skipped": str(out_path), "hint": "当天刊物已存在，FORCE=1 可覆盖"}, ensure_ascii=False))
        return 0

    search_items, search_status, search_head = collect_search(now)
    trending_names, trending_status = collect_trending(now)
    # 明确记录采集阶段完成时间，不用构建或部署时间冒充数据更新时间。
    collected_at = iso_z(utc_now())

    raw_count = search_head.get("rawCount", 0) + trending_status.get("rawCount", 0)
    for item in search_items:
        if item["name"] in trending_names:
            item["sources"].append("github-trending")

    prev_snapshot = load_previous_snapshot(today)
    scored: list[tuple[float, dict, dict, int | None]] = []
    for p in search_items:
        total, score, growth = score_project(p, prev_snapshot, trending_names, now)
        scored.append((total, p, score, growth))
    scored.sort(key=lambda x: (x[0], x[1]["stars"]), reverse=True)

    selected = scored[:TARGET_COUNT]
    if not selected:
        print("采集失败：无有效候选，保留现有刊物与快照。", file=sys.stderr)
        return 1
    zh_texts, translate_status = translate_with_cache([p["description"] for _, p, _, _ in selected])
    projects = [
        build_project(p, score, growth, zh)
        for zh, (_, p, score, growth) in zip(zh_texts, selected)
    ]

    # 全量候选快照都落盘，保证下次跑批时任意入选项都能算增速
    SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    snapshot = {p["name"]: p["stars"] for _, p, _, _ in scored}
    (SNAPSHOTS / f"{today}.json").write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=0), encoding="utf-8"
    )

    # 计算期号时排除当天已有文件，避免 FORCE 重跑导致期号跳号
    existing_issues = [
        json.loads(f.read_text(encoding="utf-8")).get("issue", 0)
        for f in EDITIONS.glob("*.json")
        if f != out_path
    ]
    degraded = any(
        s["status"] == "degraded"
        for s in (search_status + [trending_status, translate_status])
    )
    edition = {
        "date": today,
        "issue": (max(existing_issues) if existing_issues else 0) + 1,
        "title": f"今日热点：{len(projects)} 个正在升温的开源项目",
        "summary": (
            f"从 {raw_count} 条 GitHub 候选中按星标增速与活跃度截断出 {len(projects)} 个项目；"
            "事实字段来自官方接口，未经过模型改写。"
        ),
        "mode": "live",
        "editorMode": "programmatic",
        "notice": "自动化采集（GitHub Search + Trending）；中文描述为机器翻译，星标、语言等事实字段未经模型改写。",
        "collectedAt": collected_at,
        "publishedAt": iso_z(now),
        "sourceStatus": search_status + [trending_status, translate_status],
        "metadata": {"targetCount": TARGET_COUNT, "degraded": degraded},
        "pipelineStats": {
            "rawCandidateCount": raw_count,
            "normalizedCandidateCount": len(search_items) + trending_status.get("rawCount", 0),
            "dedupedCandidateCount": len(search_items),
            "eligibleCandidateCount": len(scored),
            "selectedCount": len(projects),
        },
        "projects": projects,
    }

    EDITIONS.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(edition, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "written": str(out_path),
        "selected": len(projects),
        "degraded": degraded,
        "sources": [s["status"] for s in edition["sourceStatus"]],
    }, ensure_ascii=False))
    if not projects:
        print("入选项目为 0，判定为采集失败，返回非零退出码以便 Actions 告警", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
