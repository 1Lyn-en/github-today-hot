"""展示用途分类：共享保守规则，不参与采集评分或原始排序。"""
import re

CATEGORIES = ("AI 与智能体", "开发工具", "设计创作", "游戏与多媒体", "数据与网络", "其他")


def classify_project(p):
    # 不使用名称、语言或入选理由推断用途；完整主题与明确描述优先。
    tags = {str(t).lower() for t in [*p.get('topics', []), *p.get('tags', [])]}
    text = ' '.join(str(p.get(k) or '') for k in
                    ('descriptionEn', 'descriptionZh', 'plainSummary')).lower()
    def has(pattern):
        return bool(re.search(pattern, text))
    if tags & {'cad', '3d-modeling', 'ui-design', 'ux-design', 'design-tools'} or has(
            r'\b(?:3d modeling|ui/ux|graphic design|design intelligence)\b|三维建模|图形设计|界面设计'):
        return '设计创作'
    if tags & {'browser-games', 'game-based-learning', 'video', 'audio', 'music', 'game-engine'} or has(
            r'\b(?:play games|gaming|xbox|video editing|audio player|music player)\b|视频编辑|音频播放|游戏引擎'):
        return '游戏与多媒体'
    if tags & {'crawler', 'scraping', 'ai-crawler', 'ai-scraping', 'etl', 'proxy', 'vpn', 'network', 'kubernetes'} or has(
            r'\b(?:web crawler|web scraping|etl pipeline|proxy server|vpn|network infrastructure)\b|网页采集|网络代理'):
        return '数据与网络'
    if tags & {'developer-tools', 'code-analysis', 'ast', 'sdlc', 'sdk', 'ide', 'coding'} or has(
            r'\b(?:reverse engineer(?:ing)?|software development|command runner|codebase|skills for real engineers|developer tools)\b|逆向工程|软件开发|代码库'):
        return '开发工具'
    if tags & {'ai-agents', 'agentic-ai', 'agent-harness', 'llm', 'rag', 'machine-learning', 'deep-learning'} or has(
            r'\b(?:agent harness|large language model|machine learning|language model inference)\b|大语言模型|智能体运行框架'):
        return 'AI 与智能体'
    return '其他'
