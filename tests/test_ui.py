import unittest
from html.parser import HTMLParser
import build
from ui import render_filters, render_category_button
from taxonomy import classify_project, CATEGORIES


class Options(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = []

    def handle_starttag(self, tag, attrs):
        if tag == 'button':
            self.values.append(dict(attrs))


class UiTest(unittest.TestCase):
    def test_categories_only_present_unique_and_escaped(self):
        parsed = Options()
        projects = [{'topics': ['ai-agents']}, {'descriptionEn': '3D modeling'}, {'topics': ['ai-agents']}]
        markup = render_filters(projects)
        parsed.feed(markup)
        self.assertEqual([b['data-category'] for b in parsed.values], ['', 'AI 与智能体', '设计创作'])
        self.assertEqual([b['aria-pressed'] for b in parsed.values], ['true', 'false', 'false'])
        for button in parsed.values:
            self.assertEqual(button['type'], 'button')
            self.assertEqual(button['aria-controls'], 'grid')
            self.assertIn('disabled', button)
        self.assertIn('aria-live="polite"', markup)
        escaped = Options()
        escaped.feed(render_category_button('类别<&"', '标签<&"'))
        self.assertEqual(escaped.values[0]['data-category'], '类别<&"')
        self.assertIn('标签&lt;&amp;&quot;', render_category_button('', '标签<&"'))
        self.assertEqual(render_filters([]).count('<button'), 1)
        self.assertNotIn('<input', markup)
        self.assertNotIn('<select', markup)

    def test_conservative_shared_primary_category(self):
        for project, expected in [({'name': 'ai/agent', 'descriptionEn': 'A museum exhibit'}, '其他'),
            ({'topics': ['ai'], 'descriptionEn': 'An agent directory'}, '其他'),
            ({'topics': ['ai-agents', 'cad'], 'descriptionEn': '3D modeling for AI agents'}, '设计创作'),
            ({'topics': ['ai-agents'], 'descriptionEn': 'Reverse engineering engine for AI agents'}, '开发工具'),
            ({'topics': ['ai-agents', 'browser-games']}, '游戏与多媒体'),
            ({'topics': ['ai-scraping', 'ai-agents']}, '数据与网络'),
            ({'topics': ['ai-agents']}, 'AI 与智能体'), ({}, '其他')]:
            self.assertEqual(classify_project(project), expected)
            self.assertIn(classify_project(project), CATEGORIES)

    def test_card_preserves_facts_and_bilingual_content(self):
        source = {'name': 'owner/repo', 'githubUrl': 'https://github.com/owner/repo',
                  'description': 'Original agent', 'descriptionZh': '中文代理',
                  'stars': 1234, 'recentGrowth': 8, 'growthSource': 'snapshot', 'language': 'Python'}
        original = source.copy()
        card = build.render_card(build.trim_project(source), 1)
        self.assertEqual(source, original)
        for hook in ['data-category="其他"', 'Python', 'Original agent', '中文代理', 'lang="en"', '+8',
                     'GitHub 星标：1234', 'onerror=', 'https://github.com/owner/repo']:
            self.assertIn(hook, card)
        source.pop('recentGrowth')
        self.assertNotIn('class="growth"', build.render_card(build.trim_project(source), 2))

    def test_one_active_link_each_page_and_relative_archive(self):
        dates = ['2026-12-08', '2026-12-09']
        for depth, active, trend in [('', dates[-1], False), ('../', dates[0], False), ('', None, True)]:
            nav = build.render_nav(depth, dates, active, trend)
            self.assertEqual(nav.count('aria-current="page"'), 1)
            self.assertIn(f'href="{depth}index.html"', nav)
            self.assertIn(f'href="{depth}archive/{dates[0]}.html"', nav)

    def test_reduced_home_and_native_data_disclosure(self):
        ed = build.trim_edition({
            'date': '2026-12-09', 'issue': 777, 'title': '今日热点', 'summary': '摘要',
            'collectedAt': '2026-12-09T02:15:00Z',
            'sourceStatus': [{'status': 'degraded', 'message': '来源暂不可用'}],
            'projects': [{'name': 'owner/repo', 'githubUrl': 'https://github.com/owner/repo', 'stars': 12}],
        })
        for page in [build.render_page(ed, [ed['date']], True), build.render_trends([ed], [ed['date']])]:
            self.assertNotIn('OPEN SOURCE DAILY', page)
            self.assertNotIn('第 777 期', page)
            opening = page.split('<details', 1)[1].split('>', 1)[0]
            self.assertNotIn('open', opening)
            self.assertNotIn('hidden', opening)
            details = page.split('<details', 1)[1].split('</details>', 1)[0]
            for hook in ['<summary>', '数据说明', 'class="freshness"', 'data-collected-at=',
                         'data-stale-hours="26"', 'freshness-status', '数据源降级', '来源暂不可用']:
                self.assertIn(hook, details)
            self.assertGreater(page.index('<details'), page.index('id="grid"') if 'id="grid"' in page else page.index('class="trends-grid"'))
            self.assertNotIn('零框架静态构建', page)
            self.assertNotIn('无前端图表库', page)
        home = build.render_page(ed, [ed['date']], True)
        hero = home.split('<header class="hero">')[1].split('</header>')[0]
        self.assertNotIn('hero-meta', hero)
        self.assertNotIn(ed['date'], hero)
        self.assertEqual(home.count('<h1>'), 1)
        archive = build.render_page(ed, [ed['date'], '2026-12-10'], False)
        archive_hero = archive.split('<header class="hero">')[1].split('</header>')[0]
        self.assertIn(ed['date'], archive_hero)
        self.assertIn('历史归档', archive_hero)
        self.assertIn('data-state="archive"', archive)
        ed['mode'] = 'demo'
        demo_hero = build.render_page(ed, [ed['date']], True).split('<header class="hero">')[1].split('</header>')[0]
        self.assertIn('演示内容', demo_hero)
