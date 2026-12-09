import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import collect


class DailyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.editions = self.root / 'source_editions'
        self.snapshots = self.root / 'snapshots'
        self.editions.mkdir()
        for name, value in [('EDITIONS', self.editions), ('SNAPSHOTS', self.snapshots)]:
            p = patch.object(collect, name, value)
            p.start()
            self.addCleanup(p.stop)

    def test_empty_collection_does_not_write(self):
        with patch.object(collect, 'collect_search', return_value=([], [], {})), \
             patch.object(collect, 'collect_trending', return_value=(set(), {})):
            self.assertEqual(collect.main(), 1)
        self.assertEqual(list(self.editions.iterdir()), [])
        self.assertFalse(self.snapshots.exists())

    def test_translation_cache_requires_identical_source(self):
        (self.editions / '2026-12-08.json').write_text(json.dumps({'projects': [
            {'description': 'original', 'descriptionZh': '原文译文'}
        ]}), encoding='utf-8')
        with patch.object(collect, 'translate_descriptions', return_value=([''], {'message': '未配置'})) as api:
            result, status = collect.translate_with_cache(['original', 'changed'])
        self.assertEqual(result, ['原文译文', ''])
        api.assert_called_once_with(['changed'])
        self.assertEqual(status['status'], 'degraded')

    def test_force_rebuild_and_count(self):
        now = datetime(2026, 12, 9, tzinfo=timezone.utc)
        out = self.editions / '2026-12-09.json'
        out.write_text(json.dumps({'issue': 2, 'projects': []}))
        (self.editions / '2026-12-08.json').write_text(json.dumps({'issue': 1, 'projects': []}))
        item = {'name': 'owner/project', 'description': 'example', 'stars': 100,
                'githubUrl': 'https://github.com/owner/project', 'forks': 1,
                'language': 'Python', 'topics': [], 'sources': ['github-search']}
        with patch.dict('os.environ', {'FORCE': '1'}), \
             patch.object(collect, 'utc_now', return_value=now), \
             patch.object(collect, 'TARGET_COUNT', 1), \
             patch.object(collect, 'collect_search', return_value=([item], [], {'rawCount': 1})), \
             patch.object(collect, 'collect_trending', return_value=(set(), {'status': 'ok'})), \
             patch.object(collect, 'translate_with_cache', return_value=(['示例'], {'status': 'ok'})):
            self.assertEqual(collect.main(), 0)
        edition = json.loads(out.read_text())
        self.assertEqual(edition['issue'], 2)
        self.assertEqual(len(edition['projects']), 1)
        self.assertEqual(edition['projects'][0]['descriptionZh'], '示例')


if __name__ == '__main__':
    unittest.main()
