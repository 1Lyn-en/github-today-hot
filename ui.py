"""本地小组件；Feather v4.29.2 路径，许可见 assets/vendor/feather-LICENSE。"""
from html import escape
from taxonomy import CATEGORIES, classify_project

PATHS = {
    "star": '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
    "book-open": '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
}


def icon(name):
    return ('<svg class="icon" xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
            'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
            f'focusable="false">{PATHS[name]}</svg>')


def render_category_button(category, label, selected=False):
    return (f'<button type="button" data-category="{escape(category, quote=True)}" '
            f'aria-pressed="{str(selected).lower()}" aria-controls="grid" disabled>'
            f'{escape(label)}</button>')


def render_filters(projects):
    present = {classify_project(p) for p in projects}
    buttons = render_category_button('', '全部', True) + ''.join(
        render_category_button(category, category) for category in CATEGORIES if category in present)
    return (f'<div class="category-toolbar"><div id="category-filters" role="group" aria-label="项目分类">{buttons}</div>'
            f'<small id="count" role="status" aria-live="polite" aria-atomic="true">{len(projects)} 个项目</small></div>')
