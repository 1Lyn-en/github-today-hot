const test = require('node:test');
const assert = require('node:assert/strict');
const { init } = require('../assets/app.js');
function setup(categories = ['AI', '开发', 'AI']) {
  const buttons = ['', ...new Set(categories.filter(Boolean))].map(category => ({
    disabled: true, attrs: { 'data-category': category },
    getAttribute(key) { return this.attrs[key]; },
    setAttribute(key, value) { this.attrs[key] = value; },
    addEventListener(event, cb) { this[event] = cb; }
  }));
  const cards = categories.map((category, index) => ({ index, hidden: false,
    getAttribute() { return category; } }));
  const count = {}; const empty = {};
  init({ getElementById(id) { return id === 'category-filters' ? { querySelectorAll() { return buttons; } } : id === 'count' ? count : empty; }, querySelectorAll() { return cards; } });
  return { buttons, cards, count, empty };
}
test('分类单选与全部恢复：只改hidden，保留原始卡片顺序和计数', () => {
  const { buttons, cards, count, empty } = setup();
  const original = cards.slice();
  assert.equal(count.textContent, '3 个项目');
  assert.equal(empty.hidden, true);
  assert.ok(buttons.every(b => !b.disabled));
  buttons[1].click();
  assert.deepEqual(cards.map(c => c.hidden), [false, true, false]);
  assert.equal(count.textContent, '2 个项目');
  assert.deepEqual(buttons.map(b => b.attrs['aria-pressed']), ['false', 'true', 'false']);
  buttons[2].click();
  assert.deepEqual(cards.map(c => c.hidden), [true, false, true]);
  buttons[0].click();
  assert.ok(cards.every(c => !c.hidden));
  assert.equal(count.textContent, '3 个项目');
  assert.deepEqual(cards, original);
  cards.forEach((card, index) => assert.strictEqual(card, original[index]));
});
test('空刊物与无分类组件安全', () => {
  const { buttons, count, empty } = setup([]);
  buttons[0].click();
  assert.equal(count.textContent, '0 个项目');
  assert.equal(empty.hidden, false);
  init({ getElementById() { return null; } });
});
test('未知或缺失分类：全部仍显示，选择不存在类别为空且可恢复', () => {
  const { buttons, cards, count, empty } = setup(['未知<&', null]);
  buttons[1].attrs['data-category'] = '不存在'; buttons[1].click();
  assert.equal(count.textContent, '0 个项目');
  assert.equal(empty.hidden, false);
  buttons[0].click();
  assert.ok(cards.every(c => !c.hidden));
  assert.equal(count.textContent, '2 个项目');
});
