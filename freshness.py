"""采集时间归一化与静态新鲜度条；浏览器会持续更新过期状态。"""
from datetime import datetime, timedelta, timezone
from html import escape

STALE_HOURS = 26


def parse_timestamp(value):
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt.astimezone(timezone.utc) if dt.tzinfo else None
    except (ValueError, TypeError, AttributeError):
        return None


def collection_time(edition):
    if edition.get('mode') == 'demo':
        return None
    explicit = parse_timestamp(edition.get('collectedAt'))
    if explicit:
        return explicit.isoformat().replace('+00:00', 'Z')
    # 兼容旧刊，只取成功的 GitHub 采集来源，排除翻译时间。
    times = [parse_timestamp(s.get('fetchedAt')) for s in edition.get('sourceStatus', [])
             if s.get('source', '').startswith('github-') and s.get('status') == 'ok']
    times = [t for t in times if t]
    dt = max(times) if times else parse_timestamp(edition.get('publishedAt'))
    return dt.isoformat().replace('+00:00', 'Z') if dt else None


def render_freshness(edition, archived=False, now=None):
    timestamp = edition.get('collectedAt') or ''
    dt = parse_timestamp(timestamp)
    label = '本期成功采集时间' if archived else '最近成功采集时间'
    text = dt.astimezone(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S') if dt else '未知'
    stale = bool(dt and (now or datetime.now(timezone.utc)) - dt > timedelta(hours=STALE_HOURS))
    state = 'archive' if archived else 'unknown' if not dt else 'stale' if stale else 'fresh'
    status = ('历史归档，非实时数据' if archived else '采集时间未知' if not dt
              else '数据已过期，可能停更，请检查自动任务' if stale else '采集时间正常')
    return (
        f'<aside class="freshness" data-collected-at="{escape(timestamp, quote=True)}" '
        f'data-stale-hours="{STALE_HOURS}" data-archived="{str(archived).lower()}" '
        f'data-state="{state}" aria-label="采集新鲜度">'
        f'<span>{label}：<time datetime="{escape(timestamp, quote=True)}">{text}</time>（北京时间）</span>'
        f'<span class="freshness-status" role="status">{status}</span>'
        '<small>超过 26 小时提示过期；数据源降级另行标注</small></aside>'
    )
