const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const { freshnessState } = require('../assets/freshness.js');
const timestamp = '2026-12-09T02:15:00Z';
const start = Date.parse(timestamp);

test('26小时边界、未知时间、未来时钟和归档', () => {
  assert.equal(freshnessState(timestamp, start + 26 * 3600000, false, 26).state, 'fresh');
  assert.equal(freshnessState(timestamp, start + 26 * 3600000 + 1, false, 26).state, 'stale');
  assert.equal(freshnessState('', start, false, 26).state, 'unknown');
  assert.equal(freshnessState(timestamp, start - 600000, false, 26).state, 'unknown');
  assert.equal(freshnessState(timestamp, start + 100 * 3600000, true, 26).state, 'archive');
});

test('不重新构建也能从正常变成过期，无网络请求', () => {
  let now = start;
  let timer;
  const status = { textContent: '' };
  const bar = { dataset: { collectedAt: timestamp, archived: 'false', staleHours: '26' },
    querySelector: () => status };
  const window = {
    document: { querySelectorAll: () => [bar], addEventListener: () => {} },
    setInterval: (callback, interval) => { assert.equal(interval, 60000); timer = callback; },
    addEventListener: () => {}
  };
  // 不提供 fetch；脚本必须仅依赖页面时间戳及本机时钟。
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../assets/freshness.js'), 'utf8'),
    { window, Date: { parse: Date.parse, now: () => now } });
  assert.equal(bar.dataset.state, 'fresh');
  now += 27 * 3600000;
  timer();
  assert.equal(bar.dataset.state, 'stale');
  assert.match(status.textContent, /可能停更/);
});
