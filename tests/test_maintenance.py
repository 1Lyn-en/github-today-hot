import json
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

import build
from freshness import collection_time, render_freshness
from maintenance import prune_snapshots


class MaintenanceTests(unittest.TestCase):
    def test_retention_boundary_and_idempotence(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            snapshots = root / 'snapshots'
            editions = root / 'source_editions'
            snapshots.mkdir()
            editions.mkdir()
            for name in ['2026-09-10.json', '2026-09-11.json', '2026-12-09.json',
                         '2027-01-01.json', 'notes.json']:
                (snapshots / name).write_text('{}')
            (editions / '2020-01-01.json').write_text('{}')
            # 12-09 往前保留含今天的 90 个日期，边界为 09-11。
            self.assertEqual(prune_snapshots(snapshots, date(2026, 12, 9)), ['2026-09-10.json'])
            self.assertTrue((snapshots / '2026-09-11.json').exists())
            self.assertTrue((snapshots / '2026-12-09.json').exists())
            self.assertTrue((snapshots / '2027-01-01.json').exists())
            self.assertTrue((snapshots / 'notes.json').exists())
            self.assertTrue((editions / '2020-01-01.json').exists())
            self.assertEqual(prune_snapshots(snapshots, date(2026, 12, 9)), [])

    def test_invalid_window_cannot_delete(self):
        with self.assertRaises(ValueError):
            prune_snapshots('.', date.today(), 0)


class FreshnessTests(unittest.TestCase):
    def test_collection_time_excludes_translation_and_failed_source(self):
        edition = {'sourceStatus': [
            {'source': 'github-search', 'status': 'ok', 'fetchedAt': '2026-12-09T02:15:00Z'},
            {'source': 'github-trending', 'status': 'degraded', 'fetchedAt': '2026-12-09T03:00:00Z'},
            {'source': 'llm-translate', 'status': 'ok', 'fetchedAt': '2026-12-09T04:00:00Z'}]}
        self.assertEqual(collection_time(edition), '2026-12-09T02:15:00Z')
        edition['collectedAt'] = '2026-12-09T02:16:00Z'
        self.assertEqual(collection_time(edition), '2026-12-09T02:16:00Z')
        self.assertIsNone(collection_time({'mode': 'demo'}))
        self.assertIsNone(collection_time({}))

    def test_beijing_clock_and_stale_fallback(self):
        edition = {'collectedAt': '2026-12-09T02:15:00Z'}
        recent = render_freshness(edition, now=datetime(2026, 12, 9, 3, tzinfo=timezone.utc))
        self.assertIn('2026-12-09 10:15:00', recent)
        self.assertIn('data-state="fresh"', recent)
        old = render_freshness(edition, now=datetime(2026, 12, 11, tzinfo=timezone.utc))
        self.assertIn('data-state="stale"', old)
        self.assertIn('可能停更', old)
        archive = render_freshness(edition, archived=True)
        self.assertIn('data-state="archive"', archive)
        self.assertIn('本期成功采集时间', archive)

    def test_home_archive_and_trends_all_load_runtime_clock(self):
        editions = [build.trim_edition(json.loads(path.read_text(encoding='utf-8')))
                    for path in sorted(build.SRC.glob('*.json'))]
        dates = [e['date'] for e in editions]
        latest = editions[-1]
        self.assertIn('src="assets/freshness.js"', build.render_page(latest, dates, True))
        archive = build.render_page(editions[0], dates, False)
        self.assertIn('src="../assets/freshness.js"', archive)
        self.assertIn('data-state="archive"', archive)
        self.assertIn('src="assets/freshness.js"', build.render_trends(editions, dates))


if __name__ == '__main__':
    unittest.main()
