#!/usr/bin/env python3
"""保留含今天在内近 90 个 UTC 日期的候选快照；不删除刊物、不改写 Git 历史。"""
import argparse
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def prune_snapshots(directory, today, days=90):
    if days < 1:
        raise ValueError('days 必须大于 0')
    cutoff = today - timedelta(days=days - 1)
    removed = []
    for path in sorted(Path(directory).glob('*.json')):
        if not path.is_file() or path.is_symlink():
            continue
        try:
            snapshot_date = date.fromisoformat(path.stem)
        except ValueError:
            continue
        if path.stem != snapshot_date.isoformat():
            continue
        if snapshot_date < cutoff:
            path.unlink()
            removed.append(path.name)
    return removed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--days', type=int, default=90)
    args = parser.parse_args()
    if args.days < 1:
        parser.error('--days 必须大于 0')
    today = datetime.now(timezone.utc).date()
    removed = prune_snapshots(ROOT / 'snapshots', today, args.days)
    print(json.dumps({'snapshotRetentionDays': args.days, 'removed': removed,
                      'editions': 'unchanged'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
