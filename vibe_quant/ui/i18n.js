'use strict';

// Keep identifiers in the engine's language. Translate only published text at the view boundary.
const locale = (() => {
  const tags = {zh: 'zh-CN', en: 'en', ko: 'ko'};
  const storageKey = 'vibe-quant.language';
  const supported = key => Object.prototype.hasOwnProperty.call(tags, key);
  function initialLanguage() {
    try {
      const saved = localStorage.getItem(storageKey);
      if (supported(saved)) return saved;
    } catch { /* Preferences are optional in a restricted browser. */ }
    const preferences = [navigator.language, ...(navigator.languages || [])];
    return preferences.map(value => value?.toLowerCase().split('-')[0]).find(supported) || 'en';
  }

  let language = initialLanguage();
  const pair = key => Object.prototype.hasOwnProperty.call(workbenchMessages, key) ? workbenchMessages[key] : null;
  function text(key, ...args) {
    const value = (language === 'zh' ? key : pair(key)?.[language === 'en' ? 0 : 1]) ?? key;
    return args.length ? value.replace(/\{(\d+)\}/g, (_, i) => String(args[i])) : value;
  }
  const picker = document.querySelector('#language');
  // Capture static text only once, before the app creates results, inputs and user-supplied names.
  const bindings = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const original = node.data;
    const key = original.trim();
    if (pair(key)) bindings.push(() => {
      if (node.isConnected) node.data = original.replace(key, () => text(key));
    });
  }
  for (const attr of ['aria-label', 'title', 'placeholder']) {
    for (const item of document.querySelectorAll('[' + attr + ']')) {
      const source = item.getAttribute(attr);
      if (pair(source)) bindings.push(() => item.setAttribute(attr, text(source)));
    }
  }
  function apply() {
    document.documentElement.lang = tags[language];
    picker.value = language;
    for (const update of bindings) update();
  }
  function onChange(refresh) {
    picker.addEventListener('change', () => {
      if (!supported(picker.value)) return;
      language = picker.value;
      try { localStorage.setItem(storageKey, language); } catch { /* Still works for this tab. */ }
      apply();
      refresh();
    });
  }
  function searchable(...values) {
    return values.filter(Boolean).flatMap(value => [value, ...(pair(value) || [])]).join(' ').toLowerCase();
  }
  const separator = () => language === 'zh' ? '、' : ', ';
  function schedule(value) {
    const match = /^每 (\d+) 个交易日调仓$/.exec(value);
    return match ? text('每 {0} 个交易日调仓', match[1]) : text(value);
  }
  function rule(value) {
    if (language === 'zh' || pair(value)) return text(value);
    const pool = /^(.+)，剔除 ST 和当日无成交股票，上市满 (\d+) 个交易日(?:，20 日平均成交额不低于 ([\d,]+) 万元)?。$/.exec(value);
    if (pool) {
      const boards = pool[1].split('、').map(name => text(name)).join(separator());
      const floor = pool[3] ? text('，20 日平均成交额不低于 {0} 万元', (Number(pool[3].replaceAll(',', '')) * 10000).toLocaleString(tags[language])) : '';
      return text('{0}，剔除 ST 和当日无成交股票，上市满 {1} 个交易日{2}。', boards, pool[2], floor);
    }
    const size = /^模拟本金 ([\d,]+) 元，最多持有 (\d+) 只，每只目标为组合的 1\/\2，不足时留现金。$/.exec(value);
    if (size) return text('模拟本金 {0} 元，最多持有 {1} 只，每只目标为组合的 1/{1}，不足时留现金。', size[1], size[2]);
    const cycle = /^(.+调仓)，以前一交易日收盘后的排名为准。$/.exec(value);
    if (cycle) return text('{0}，以前一交易日收盘后的排名为准。', schedule(cycle[1]));
    const keep = /^卖出不再符合条件或跌出前 (\d+) 名的股票，按最新排名依次补齐。(保留的股票.+。)$/.exec(value);
    if (keep) return text('卖出不再符合条件或跌出前 {0} 名的股票，按最新排名依次补齐。{1}', keep[1], text(keep[2]));
    return value;
  }
  function checks(value) {
    return value.split('　/　').map(part => part.split(' · ').map(item => text(item)).join(' · ')).join('　/　');
  }
  function month(index) {
    return language === 'en'
      ? new Intl.DateTimeFormat('en', {month: 'short'}).format(new Date(2000, index - 1, 1))
      : text('{0}月', index);
  }

  // The CLI and API keep their original machine-readable contract. Match only known
  // server messages, including the field names and dates supplied by the engine.
  const formats = Object.keys(serviceMessages)
    .filter(key => key.includes('{0}'))
    .sort((a, b) => Number(a.startsWith('{')) - Number(b.startsWith('{')) || b.length - a.length)
    .map(key => {
      const parts = key.split(/\{\d+\}/).map(part => part.replace(/[.*+?^\x24{}()|[\]\\]/g, '\\$&'));
      const pattern = parts.map((part, i) => {
        if (!i) return part;
        return (part === ' ' ? '(\\S+)' : '(.+?)') + part;
      }).join('');
      return [key, new RegExp('^' + pattern + '$')];
    });

  function explain(message, depth = 0) {
    if (!message || language === 'zh' || !/[\u3400-\u9fff]/.test(message)) return message;
    if (pair(message)) return text(message);
    if (depth >= 4 || message.length > 2048) return text('本机请求失败，请检查输入或重试。');
    const suffix = message.match(/，(?:须提供连续 \d+ 个所需交易日的历史数据或当日已计算值|可为自定义策略显式关闭 ST 过滤后探索)$/);
    if (suffix && suffix.index) {
      return explain(message.slice(0, suffix.index), depth + 1) + explain(suffix[0], depth + 1);
    }
    for (const [key, pattern] of formats) {
      const match = pattern.exec(message);
      if (match) {
        // Industry names come from the user's data, so unknown ones are shown as they are.
        const read = key.startsWith('数据里没有行业') ? value => text(value) : value => explain(value, depth + 1);
        return text(key, ...match.slice(1).map(read));
      }
    }
    return text('本机请求失败，请检查输入或重试。');
  }

  apply();
  return {text, rule, schedule, checks, month, onChange, searchable, separator, explain,
    get tag() { return tags[language]; }};
})();
const t = locale.text;
