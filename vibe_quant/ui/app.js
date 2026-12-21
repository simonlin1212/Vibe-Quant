'use strict';

const $ = (selector, scope = document) => scope.querySelector(selector);
const $$ = (selector, scope = document) => [...scope.querySelectorAll(selector)];
const form = $('#strategy-form');
const controls = form.elements;
const runButton = $('#run-backtest');
const mobileRun = $('#run-mobile');
const SVG = 'http://www.w3.org/2000/svg';
const sourceNames = {synthetic: '合成示例', astock: '公开历史行情', import: '本机 CSV'};
const defaults = {
  template: 0, capital: 100000, slots: 4, keep: 8, frequency: 'weekly', reweight: false,
  sizing: 'slots', retry_sells: false, boards: ['main', 'gem', 'star'], industries: [], exclude_st: true, min_age: 20, filters: [],
  ranks: [{key: 'bias20', direction: 'asc', weight: 1}],
  commission: 0.0003, min_fee: 5, stamp: 0.0005, slippage: 0.0005, benchmark: 'equal',
};
const numericKeys = ['capital', 'slots', 'keep', 'min_age', 'commission', 'min_fee', 'stamp', 'slippage'];
const frequencyNames = {
  daily: '每天', weekly: '每周', monthly: '每月',
  'weekly-mon': '每周一收盘选股、下一交易日', 'weekly-tue': '每周二收盘选股、下一交易日',
  'weekly-wed': '每周三收盘选股、下一交易日', 'weekly-thu': '每周四收盘选股、下一交易日',
  'weekly-fri': '每周五收盘选股、下一交易日',
};
// 模板可以自带资金分配方式和成本，没带的用页面默认值
const policyKeys = ['sizing', 'commission', 'min_fee', 'stamp', 'slippage'];
const operators = ['>', '>=', '<', '<=', '==', '!='];
const libraryGroups = ['ETF 轮动', '量价信号', '小市值', '红利策略', '低波与风控', '低估值', '多因子组合', '质量成长'];
const pageSize = 20;
const app = {
  payload: null, result: null, resultContext: null, revision: 0, dirty: false, funds: false, ownStamp: false, running: false, dataPending: false,
  datasetRequest: 0, runRequest: 0, currentView: 'workspace', mode: 'nav', issue: '',
  libraryId: 1, libraryGroup: '', libraryRunning: false,
  reportTab: 'holdings', page: 0, configExtra: {}, filters: [], ranks: [], industries: [], cleanConfig: null, pendingLibraryRun: null,
};
let toastTimer;
let toastError = '';

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function svgNode(tag, attributes = {}, text) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

function icon(id) {
  const node = svgNode('svg', {class: 'icon', 'aria-hidden': 'true'});
  node.append(svgNode('use', {href: `#i-${id}`}));
  return node;
}

function button(text, className, callback) {
  const node = element('button', text, className);
  node.type = 'button';
  node.addEventListener('click', callback);
  return node;
}

function option(value, label) {
  return new Option(label, value);
}

function empty(node, message) {
  node.replaceChildren(element('p', message, 'empty'));
}

function toast(message, error = false) {
  const note = $('#toast');
  toastError = error ? message : '';
  note.textContent = error ? locale.explain(message) : message;
  note.classList.toggle('error', error);
  note.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { note.hidden = true; }, error ? 7500 : 3400);
}

async function api(path, payload) {
  const init = payload === undefined ? undefined : {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload),
  };
  let response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new Error('无法连接到本机服务。请检查工作台是否仍在运行。');
  }
  const data = await response.json();
  if (!response.ok || !data.ok) throw new Error(data.error || '本机请求未完成。');
  return data;
}

function isNumber(value) { return typeof value === 'number' && Number.isFinite(value); }
function number(value, digits = 0) {
  return isNumber(value) ? new Intl.NumberFormat(locale.tag, {maximumFractionDigits: digits}).format(value) : '—';
}
function fixed(value, digits = 2) { return isNumber(value) ? value.toFixed(digits) : '—'; }
function percent(value, signed = false, digits = 2) {
  if (!isNumber(value)) return '—';
  return `${signed && value > 0 ? '+' : ''}${(value * 100).toFixed(digits)}%`;
}
function direction(value) { return value > 0 ? 'up' : value < 0 ? 'down' : ''; }
function nameOf(dataset) {
  if (dataset.source === 'synthetic') return t('合成示例');
  if (dataset.source === 'import' && dataset.name === 'CSV 导入') return t('CSV 导入');
  return dataset.source === 'astock' ? t(dataset.name) : dataset.name;
}
function active() { return app.payload?.active; }
function strategyCode(id) { return `VQ${String(id).padStart(2, '0')}`; }

function communityURL(template) {
  if (!template) return '';
  try {
    const url = new URL(template.url);
    if (url.origin === 'https://www.vibe-quant.com' && url.pathname === '/community/' && /^\d+$/.test(url.searchParams.get('post'))) {
      return url.href;
    }
    if (url.origin === 'https://www.joinquant.com' && /^\/post\/\d+$/.test(url.pathname)) return url.href;
  } catch {
    // The catalog can also supply the public post number.
  }
  return Number.isInteger(template.post) && template.post > 0 ? `https://www.vibe-quant.com/community/?post=${template.post}` : '';
}

function setLink(link, url) {
  link.hidden = !url;
  if (url) link.href = url;
  else link.removeAttribute('href');
}

// 社区策略链到原帖，其余策略链到各自写明的出处
function setSourceLink(link, template, label) {
  setLink(link, communityURL(template));
  link.querySelector('span').textContent = t(template?.source ? '打开策略出处' : label);
}

function ruleEntries(template) {
  const entries = Array.isArray(template.rules) ? template.rules : Object.entries(template.rules ?? {});
  const label = name => template.codes && name === '股票池' ? 'ETF 池' : name;
  return entries.map(([name, value]) => [t(label(name)), locale.rule(value)]);
}

function duplicateDataName(dataset) {
  return app.payload.datasets.some(other => other.id !== dataset.id && nameOf(other) === nameOf(dataset));
}

function showView(view, updateHash = true) {
  if (!['workspace', 'data', 'library', 'factors', 'report'].includes(view)) view = 'workspace';
  const changed = app.currentView !== view;
  app.currentView = view;
  for (const screen of $$('.screen')) screen.hidden = screen.id !== view;
  for (const nav of $$('.navigation [data-view]')) {
    const selected = nav.dataset.view === view;
    nav.classList.toggle('active', selected);
    if (selected) nav.setAttribute('aria-current', 'page');
    else nav.removeAttribute('aria-current');
  }
  if (updateHash && location.hash !== `#${view}`) history.replaceState(null, '', `#${view}`);
  if (changed) window.scrollTo(0, 0);
  if (view === 'library' && changed) renderLibrary();
  renderCharts();
}

function populateDatasets() {
  const selector = $('#active-dataset');
  selector.replaceChildren(...app.payload.datasets.map(dataset => option(
    dataset.id, duplicateDataName(dataset) ? `${dataset.id.slice(0, 8)} · ${nameOf(dataset)}` : nameOf(dataset),
  )));
  selector.value = active().id;
  selector.disabled = app.dataPending;
}

function clearBacktest() {
  app.result = null;
  app.resultContext = null;
  app.issue = '';
  app.dirty = false;
  app.running = false;
  app.runRequest++;
  app.page = 0;
}

async function loadData(id, resetDates = true) {
  const request = ++app.datasetRequest;
  app.dataPending = true;
  $('#active-dataset').disabled = true;
  updateRunButton();
  if (app.payload && app.currentView === 'library') renderLibrary();
  try {
    const payload = await api(`/api/state?dataset=${encodeURIComponent(id)}`);
    if (request !== app.datasetRequest) return false;
    const changed = active()?.id !== payload.active.id;
    app.payload = payload;
    if (changed) {
      clearBacktest();
      if (resetDates) {
        controls.start.value = '';
        controls.end.value = payload.active.end || '';
        if (app.cleanConfig) {
          app.cleanConfig.start = undefined;
          app.cleanConfig.end = payload.active.end || undefined;
        }
      }
    }
    populateDatasets();
    populateOptions();
    renderRuleInputs();
    renderTemplate();
    renderData();
    renderLibrary();
    renderFactors(true);
    renderStrategies();
    renderResult();
    return true;
  } finally {
    if (request === app.datasetRequest) {
      app.dataPending = false;
      $('#active-dataset').disabled = !app.payload;
      if (active()) $('#active-dataset').value = active().id;
      updateRunButton();
      if (app.payload && app.currentView === 'library') renderLibrary();
    }
  }
}

function selectedTemplate() {
  const id = Number(controls.template.value);
  return app.payload?.templates.find(template => template.id === id);
}

function populateOptions() {
  const selected = controls.template.value || '0';
  const templates = app.payload.templates.map(template => option(
    template.id, `${strategyCode(template.id)} · ${t(template.title)}${template.available ? '' : t('（缺数据）')}`,
  ));
  controls.template.replaceChildren(option(0, t('自定义组合')), ...templates);
  controls.template.value = selected;
  const benchmark = controls.benchmark.value || 'equal';
  controls.benchmark.replaceChildren(option('equal', t('样本等权')), ...active().codes.map(code => option(code, code)));
  if (benchmark !== 'equal' && !active().codes.includes(benchmark)) {
    controls.benchmark.append(option(benchmark, t('{0}（当前数据缺失）', benchmark)));
  }
  controls.benchmark.value = benchmark;
  renderIndustries();
}

// 选过、但当前数据里没有的行业也列出来，换数据集时不悄悄丢掉
function renderIndustries() {
  const known = app.payload?.industries ?? [];
  const missing = app.industries.filter(name => !known.includes(name));
  $('#industry-details').hidden = (!known.length && !missing.length) || $('input[name="boards"][value="etf"]', form).checked;
  $('#industry-count').textContent = app.industries.length ? t('{0} 项', app.industries.length) : t('不限');
  $('#industry-list').replaceChildren(...[...known, ...missing].map(name => {
    const label = element('label', undefined, 'check');
    const input = element('input');
    input.type = 'checkbox';
    input.checked = app.industries.includes(name);
    input.addEventListener('change', () => {
      app.industries = input.checked ? [...app.industries, name] : app.industries.filter(item => item !== name);
      $('#industry-count').textContent = app.industries.length ? t('{0} 项', app.industries.length) : t('不限');
    });
    label.append(input, document.createTextNode(known.includes(name) ? t(name) : t('{0}（当前数据缺失）', name)));
    return label;
  }));
}

// 内置模板只认这几项；股票池、行业、上市天数、成交额门槛、筛选和排序由模板自己定，写进去会让人误读
const templateKeys = ['template', 'start', 'end', 'frequency', 'capital', 'slots', 'keep', 'reweight',
  'sizing', 'retry_sells', 'commission', 'min_fee', 'stamp', 'slippage', 'benchmark'];

function readConfig() {
  const config = {...app.configExtra, template: Number(controls.template.value)};
  for (const key of ['start', 'end']) {
    if (controls[key].value) config[key] = controls[key].value;
    else delete config[key];
  }
  for (const key of numericKeys) config[key] = controls[key].value === '' ? null : Number(controls[key].value);
  config.frequency = controls.frequency.value === 'custom' ? Number(controls.interval.value) : controls.frequency.value;
  config.boards = $$('input[name="boards"]:checked', form).map(input => input.value);
  config.exclude_st = controls.exclude_st.checked;
  config.industries = tradesFunds() ? [] : app.industries;
  config.reweight = controls.reweight.checked;
  config.sizing = controls.sizing.value;
  config.retry_sells = controls.retry_sells.checked;
  config.filters = app.filters;
  config.ranks = app.ranks;
  config.benchmark = controls.benchmark.value || 'equal';
  if (!config.template) return config;
  return Object.fromEntries(templateKeys.filter(key => key in config).map(key => [key, config[key]]));
}

function configSnapshot() {
  return JSON.parse(JSON.stringify(readConfig()));
}

function configFingerprint(config) {
  const {start, end, ...settings} = config;
  return JSON.stringify([start, end, settings]);
}

function normalizeConfig(config) {
  if (!config || typeof config !== 'object' || Array.isArray(config)) throw new Error(t('策略配置须为 JSON 对象。'));
  const sid = config.template ?? 0;
  if (!Number.isInteger(sid) || sid < 0 || sid > 42) throw new Error(t('策略模板编号须为 0 到 42。'));
  const etf = !sid && Array.isArray(config.boards) && config.boards.includes('etf');
  if (sid && config.industries?.length) throw new Error(t('industries 只适用于 template=0 的自定义策略'));
  if (etf && config.industries?.length) throw new Error(t('industries 只适用于股票，ETF 没有行业分类'));
  for (const [key, label] of [['exclude_st', t('剔除 ST')], ['reweight', t('重新等权')], ['retry_sells', t('清仓没卖完的每日接着卖')]]) {
    if (key in config && typeof config[key] !== 'boolean') throw new Error(t('配置中的「{0}」须为 true 或 false。', label));
  }
  for (const key of ['start', 'end']) {
    if (!(key in config)) continue;
    const value = config[key];
    const date = new Date(value);
    if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value) ||
        !Number.isFinite(date.getTime()) || date.toISOString().slice(0, 10) !== value) {
      throw new Error(t('配置中的日期须使用 YYYY-MM-DD。'));
    }
  }
  const policy = app.payload?.templates.find(template => template.id === sid);
  const fixed = ['boards', 'codes', 'exclude_st', 'filters', 'min_age', 'min_pool', 'ranks']
    .filter(key => key in config && (policy?.codes || ['codes', 'min_pool'].includes(key)));
  if (fixed.length) throw new Error(t('{0} 由内置策略固定，不能在回测配置里改', fixed.join('、')));
  if ((config.sizing ?? policy?.sizing) === 'epo' && config.reweight === false) {
    throw new Error(t('sizing=epo 每次都按新仓位调整，reweight 须为 true'));
  }
  return {...defaults, ...(etf ? {stamp: 0} : {}), ...templateOptions(policy), ...config};
}

function templateOptions(policy) {
  if (!policy) return {};
  const cycle = String(policy.rebalance ?? '');
  let frequency = 'weekly';
  if (cycle.startsWith('每月')) frequency = 'monthly';
  else if (cycle.startsWith('每个')) frequency = 'daily';
  else if (!cycle.startsWith('每周') && cycle.match(/\d+/)) frequency = Number(cycle.match(/\d+/)[0]);
  const options = {capital: policy.capital, slots: policy.slots, keep: policy.keep, frequency, reweight: policy.reweight};
  for (const key of policyKeys) if (key in policy) options[key] = policy[key];
  return options;
}

function syncSizing() {
  const epo = controls.sizing.value === 'epo';
  if (epo) controls.reweight.checked = true;
  controls.reweight.disabled = epo;
  $('#reweight-equal').hidden = epo;
  $('#reweight-epo').hidden = !epo;
}

function tradesFunds() {
  const template = selectedTemplate();
  if (template) return Boolean(template.codes);
  const boards = $$('input[name="boards"]:checked', form);
  return boards.length ? boards.some(input => input.value === 'etf') : app.funds;
}

// ETF 卖出不收印花税。在股票和 ETF 之间切换时换默认税率，和默认不同的税率算用户自己填的，不动
function defaultStamp() {
  return app.funds ? 0 : defaults.stamp;
}

function noteStamp() {
  app.funds = tradesFunds();
  app.ownStamp = Number(controls.stamp.value) !== defaultStamp();
}

function syncStamp() {
  app.funds = tradesFunds();
  if (!app.ownStamp) controls.stamp.value = defaultStamp();
}

function applyTemplate() {
  const policy = selectedTemplate();
  // 换进或换出自带成本的模板时，分配方式和成本一起换；其余模板之间切换，保留用户填的
  const own = [app.lastTemplate, policy].some(item => item && policyKeys.some(key => key in item));
  const base = own ? Object.fromEntries(policyKeys.map(key => [key, defaults[key]])) : {};
  if (policy) setCapitalInputs({...base, ...templateOptions(policy)});
  else if (own) setCapitalInputs({...configSnapshot(), ...base});
  if (own) app.ownStamp = false;
  syncStamp();
  renderTemplate();
  markChanged();
}

function setCapitalInputs(config) {
  for (const key of ['capital', 'slots', 'keep']) controls[key].value = config[key];
  controls.reweight.checked = config.reweight;
  for (const key of policyKeys) if (key in config) controls[key].value = config[key];
  syncSizing();
  if (Number.isInteger(config.frequency)) {
    controls.frequency.value = 'custom';
    controls.interval.value = config.frequency;
  } else {
    controls.frequency.value = config.frequency;
  }
  $('#frequency-custom').hidden = controls.frequency.value !== 'custom';
}

function writeConfig(raw) {
  const config = normalizeConfig(raw);
  if (!Array.isArray(config.industries) || config.industries.some(name => typeof name !== 'string')) {
    throw new Error(t('配置中的「{0}」无效。', t('限定行业')));
  }
  if (!['slots', 'picks', 'epo'].includes(config.sizing)) throw new Error(t('配置中的「{0}」无效。', t('资金分配')));
  if (!Array.isArray(config.boards) || !Array.isArray(config.filters) || !Array.isArray(config.ranks) ||
      [...config.filters, ...config.ranks].some(row => !row || typeof row.key !== 'string')) {
    throw new Error(t('请核对配置中的股票池、筛选条件和排序因子。'));
  }
  // 用作对象的键时 ['weekly'] 会变成 'weekly'，所以先认类型
  const {frequency, benchmark} = config;
  if (!(typeof frequency === 'string' && Object.hasOwn(frequencyNames, frequency)) && !(Number.isInteger(frequency) && frequency > 0)) {
    throw new Error(t('frequency 须为 daily、weekly、weekly-mon 至 weekly-fri、monthly 或正整数'));
  }
  if (typeof benchmark !== 'string') throw new Error(t('配置中的「{0}」无效。', t('对照基准')));
  if (numericKeys.some(key => !isNumber(config[key]))) {
    throw new Error(t('配置中的资金、费率、调仓或数量参数无效。'));
  }
  app.configExtra = {...raw};
  controls.template.value = String(config.template);
  controls.start.value = config.start ?? '';
  controls.end.value = config.end ?? '';
  for (const key of numericKeys) controls[key].value = config[key];
  setCapitalInputs(config);
  for (const input of $$('input[name="boards"]', form)) input.checked = config.boards.includes(input.value);
  noteStamp();
  controls.exclude_st.checked = config.exclude_st;
  controls.retry_sells.checked = config.retry_sells;
  app.industries = [...config.industries];
  renderIndustries();
  if (![...controls.benchmark.options].some(item => item.value === config.benchmark)) {
    controls.benchmark.append(option(config.benchmark, t('{0}（当前数据缺失）', config.benchmark)));
  }
  controls.benchmark.value = config.benchmark;
  app.filters = config.filters.map(row => ({...row}));
  app.ranks = config.ranks.map(row => ({...row}));
  app.cleanConfig = configSnapshot();
  renderTemplate();
  renderRuleInputs();
}

function renderTemplate() {
  const template = selectedTemplate();
  app.lastTemplate = template;
  setSourceLink($('#template-community'), template, '打开社区原帖');
  $('#custom-rules').hidden = Boolean(template);
  $('#locked-rules').hidden = !template;
  const status = $('#template-status');
  status.textContent = template ? (template.available ? t('模板规则锁定') : t('模板缺数据')) : t('自定义');
  status.classList.toggle('warning', Boolean(template && !template.available));
  $('#template-note').hidden = !template || template.available;
  if (template) {
    $('#template-rules').replaceChildren(...ruleEntries(template).map(([key, value]) => {
      const entry = element('li');
      entry.append(element('strong', key), document.createTextNode(String(value)));
      return entry;
    }));
    $('#template-note').textContent = t('这个模板需要补充 {0}。', template.missing?.map(key => t(key)).join(locale.separator()) || t('历史截面数据'));
  }
  const missingST = active()?.report?.missing_fields?.st > 0;
  $('#st-notice').hidden = !missingST || Boolean(template) || $('input[name="boards"][value="etf"]', form).checked;
  $('#st-notice').textContent = controls.exclude_st.checked
    ? t('部分历史日期缺少 ST 标记。可补齐标记，或自行取消「剔除 ST 股票」后运行自定义规则。')
    : t('你已关闭 ST 过滤。结果包含 ST 状态未知的样本。');
  updateRunButton();
}

function factorOptions(key) {
  const factors = app.payload?.factors ?? [];
  const items = factors.map(factor => option(factor.key, `${t(factor.label)}${factor.available ? '' : t('（缺数据）')}`));
  if (!factors.some(factor => factor.key === key)) items.push(option(key, t('{0}（缺数据）', key)));
  return items;
}

// Refresh labels in place so the browser keeps partially entered numbers (e.g. "1e").
function refreshRuleLabels() {
  for (const kind of ['filter', 'rank']) {
    const rows = app[`${kind}s`];
    const isRank = kind === 'rank';
    $(`#${kind}-count`).textContent = rows.length ? t('{0} 项', rows.length) : '';
    $$(`#${kind}-list .rule-row`).forEach((box, index) => {
      const row = rows[index];
      const [factor, choice] = $$('select', box);
      const amount = $('input', box);
      factor.setAttribute('aria-label', `${isRank ? t('排序因子') : t('筛选字段')} ${index + 1}`);
      factor.replaceChildren(...factorOptions(row.key));
      factor.value = row.key;
      choice.setAttribute('aria-label', isRank ? t('排序方向') : t('比较方式'));
      const sides = isRank ? [['asc', t('升序')], ['desc', t('降序')]] : operators.map(op => [op, op]);
      choice.replaceChildren(...sides.map(([value, label]) => option(value, label)));
      choice.value = isRank ? row.direction : row.op;
      amount.placeholder = isRank ? t('权重') : t('数值');
      amount.setAttribute('aria-label', isRank ? t('因子权重') : t('筛选阈值'));
      $('button', box).setAttribute('aria-label', t('移除第 {0} 项', index + 1));
    });
  }
}

function renderRuleInputs() {
  for (const kind of ['filter', 'rank']) {
    const rows = app[`${kind}s`];
    $(`#${kind}-list`).replaceChildren(...rows.map((row, index) => {
      const isRank = kind === 'rank';
      const box = element('div', undefined, 'rule-row');
      const factor = element('select');
      factor.addEventListener('change', () => { row.key = factor.value; });
      const choice = element('select');
      const field = isRank ? 'direction' : 'op';
      choice.addEventListener('change', () => { row[field] = choice.value; });
      const amount = element('input');
      amount.type = 'number';
      amount.step = 'any';
      const key = isRank ? 'weight' : 'value';
      amount.value = isRank && row[key] === undefined ? 1 : (row[key] ?? '');
      amount.addEventListener('input', () => { row[key] = amount.value === '' ? null : Number(amount.value); });
      const remove = button('', 'button icon-button', () => { rows.splice(index, 1); renderRuleInputs(); markChanged(); });
      remove.append(icon('close'));
      box.append(factor, choice, amount, remove);
      return box;
    }));
  }
  refreshRuleLabels();
}

function markChanged() {
  app.revision++;
  app.dirty = Boolean(app.result);
  app.issue = '';
  renderResultStatus();
}

function updateRunButton() {
  const disabled = !active() || app.dataPending || app.running || selectedTemplate()?.available === false;
  for (const action of [runButton, mobileRun]) {
    action.disabled = disabled;
    $('span', action).textContent = app.running ? t('正在计算') : t('运行回测');
    action.setAttribute('aria-busy', String(app.running));
  }
}

async function runBacktest(initial = false) {
  if (!active() || app.running || $('#run-backtest').disabled) return;
  const runRequest = ++app.runRequest;
  const revision = app.revision;
  const dataset = active();
  const config = configSnapshot();
  const template = selectedTemplate();
  app.running = true;
  app.issue = '';
  updateRunButton();
  renderResultStatus();
  try {
    const outcome = await api('/api/backtest', {dataset: dataset.id, config});
    if (runRequest !== app.runRequest) return;
    app.result = outcome;
    app.resultContext = {source: outcome.source ?? dataset.source, config, template};
    app.dirty = revision !== app.revision;
    app.page = 0;
    if (!app.dirty) {
      for (const key of ['start', 'end']) {
        if (config[key]) continue;
        controls[key].value = outcome[key];
        if (app.cleanConfig && !app.cleanConfig[key]) app.cleanConfig[key] = outcome[key];
      }
    }
    if (!initial) {
      toast(t('回测已完成。'));
      if (app.currentView === 'workspace' && matchMedia('(max-width: 760px)').matches) {
        const behavior = matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth';
        $('#work-metrics').scrollIntoView({behavior});
      }
    }
  } catch (error) {
    if (runRequest !== app.runRequest) return;
    app.issue = error.message;
    toast(error.message, true);
  } finally {
    if (runRequest === app.runRequest) {
      app.running = false;
      updateRunButton();
      renderResult();
    }
  }
}

function renderMetrics() {
  const summary = app.result?.summary ?? {};
  const metrics = [
    [t('累计收益'), percent(summary.total_return, true), summary.total_return, t('基准 {0}', percent(summary.benchmark_return, true))],
    [t('年化收益'), percent(summary.annual_return, true), summary.annual_return],
    [t('最大回撤'), percent(summary.max_drawdown), summary.max_drawdown],
    [t('夏普比率'), fixed(summary.sharpe)],
    [t('模拟成交'), number(summary.trade_count), 0, isNumber(summary.fees) ? t('费用 ¥{0}', number(summary.fees, 2)) : ''],
    [t('基准收益'), percent(summary.benchmark_return, true), summary.benchmark_return, '', true],
  ];
  for (const strip of [$('#work-metrics'), $('#report-metrics')]) {
    strip.replaceChildren(...metrics.map(([label, value, change, note, mobile]) => {
      const metric = element('div', undefined, mobile ? 'metric mobile-metric' : 'metric');
      metric.append(element('div', label, 'metric-label'), element('div', value, `metric-value ${direction(change)}`));
      if (note && app.result) metric.append(element('div', note, label === t('累计收益') ? 'metric-note benchmark-note' : 'metric-note'));
      return metric;
    }));
  }
  const extra = $('#report-extra');
  extra.hidden = !isNumber(summary.average_holdings);
  extra.textContent = extra.hidden ? '' : [
    t('卡玛比率 {0}', fixed(summary.calmar)),
    t('年化单边换手 {0} 倍', number(summary.annual_turnover, 2)),
    t('平均持股 {0} 只', number(summary.average_holdings, 1)),
    t('平均现金占比 {0}', percent(summary.average_cash)),
  ].join(' · ');
}

function renderResultStatus() {
  const dataset = active();
  const result = app.result;
  const name = dataset ? nameOf(dataset) : '';
  const template = app.resultContext?.template;
  if (dataset) $('#workspace-context').textContent = t('{0} · {1} 只样本 · {2} 至 {3}', name, number(dataset.codes.length), dataset.start || '—', dataset.end || '—');
  const interval = result ? t('{0} 至 {1}', result.start, result.end) : '';
  const strategy = template ? `${strategyCode(template.id)} ${t(template.title)}` : '';
  let status = result ? [name, strategy, interval].filter(Boolean).join(' · ') : t('运行回测后查看净值与基准');
  if (app.running) status = result ? t('{0} · 正在重算', status) : t('正在计算历史区间');
  $('#work-chart-meta').textContent = status;
  $('#report-chart-meta').textContent = status;
  $('#report-context').textContent = result ? `${status}${app.dirty ? t(' · 策略已修改，当前为上次结果') : ''}` : t('选择策略并运行回测后查看');
  setSourceLink($('#report-community'), template, '社区原帖');
  const copy = $('#copy-report-summary');
  copy.disabled = !result || !app.resultContext || app.dirty || app.running;
  copy.title = app.dirty ? t('请重新运行策略后复制讨论摘要') : '';
  const message = locale.explain(app.issue) || (app.dirty ? t('策略已修改。图表与报告保留上次结果，请重新运行。') : '');
  $('#workspace-notice').textContent = message;
  $('#workspace-notice').hidden = !message;
  for (const range of [$('#work-chart-range'), $('#report-chart-range')]) {
    range.textContent = result ? `${result.start} — ${result.end}` : '';
  }
}

function renderResult() {
  renderMetrics();
  renderResultStatus();
  renderCharts();
  renderMonths($('#work-months'), app.result?.monthly ?? [], false);
  renderMonths($('#report-months'), app.result?.monthly ?? [], true);
  const warnings = app.result?.warnings ?? [];
  $('#report-warnings').hidden = !warnings.length;
  $('#warning-list').replaceChildren(...warnings.map(warning => element('li', locale.explain(warning))));
  $('#export-report-json').disabled = !app.result;
  $('#export-report-csv').disabled = !app.result;
  renderReportTable();
}

function renderCharts() {
  for (const node of $$('[data-chart-mode]')) node.setAttribute('aria-pressed', String(node.dataset.chartMode === app.mode));
  for (const key of $$('.benchmark-key')) key.hidden = app.mode !== 'nav';
  for (const chart of [$('#work-chart'), $('#report-chart')]) {
    if (!chart.clientWidth) continue;
    if (app.result?.curve?.length) drawChart(chart, app.result.curve);
    else {
      chart.removeAttribute('tabindex');
      chart.onpointermove = chart.onpointerleave = chart.onkeydown = null;
      empty(chart, app.running ? t('正在计算净值序列…') : t('运行回测后显示曲线'));
    }
  }
}

function drawChart(container, curve) {
  const width = container.clientWidth;
  const height = container.clientHeight;
  const mobile = width < 480;
  const chart = svgNode('svg', {viewBox: `0 0 ${width} ${height}`, 'aria-hidden': 'true'});
  const margin = {top: 12, right: mobile ? 14 : 24, bottom: height - 29, left: mobile ? 48 : 62};
  const drawdown = app.mode === 'drawdown';
  const primary = row => drawdown ? row.drawdown : row.nav;
  const data = curve.map(primary);
  if (!drawdown) data.push(...curve.map(row => row.benchmark).filter(isNumber));
  let low = Math.min(...data);
  let high = Math.max(...data);
  const span = Math.max(high - low, drawdown ? 0.012 : 0.045);
  low -= span * .11;
  high = drawdown ? 0 : high + span * .09;
  const rawStep = (high - low) / (mobile ? 4 : 5);
  const unit = 10 ** Math.floor(Math.log10(rawStep));
  const step = [1, 2, 2.5, 5, 10].find(factor => factor >= rawStep / unit) * unit;
  low = Math.floor(low / step) * step;
  high = Math.ceil(high / step) * step;
  const x = index => margin.left + (width - margin.right - margin.left) * index / Math.max(1, curve.length - 1);
  const y = value => margin.top + (margin.bottom - margin.top) * (high - value) / (high - low);
  const valueLabel = value => drawdown ? percent(value, false, Math.abs(step) < .01 ? 1 : 0) : fixed(value, step < .02 ? 3 : 2);
  const xEnd = x(curve.length - 1);

  for (let tick = Math.round(low / step); tick <= Math.round(high / step); tick++) {
    const value = tick * step;
    chart.append(svgNode('line', {x1: margin.left, y1: y(value), x2: xEnd, y2: y(value), class: 'chart-grid'}));
    chart.append(svgNode('text', {x: margin.left - 9, y: y(value) + 4, class: 'chart-axis', 'text-anchor': 'end'}, valueLabel(value)));
  }
  const dates = Math.min(mobile ? 3 : 5, curve.length);
  for (let i = 0; i < dates; i++) {
    const index = Math.round(i * (curve.length - 1) / Math.max(1, dates - 1));
    const position = x(index);
    chart.append(svgNode('line', {x1: position, y1: margin.top, x2: position, y2: margin.bottom, class: 'chart-grid'}));
    const date = curve[index].date;
    chart.append(svgNode('text', {
      x: i === dates - 1 ? xEnd : position, y: height - 6, class: 'chart-axis', 'text-anchor': i === dates - 1 ? 'end' : 'middle',
    }, mobile ? date.slice(5) : date));
  }

  const path = getter => curve.map((row, i) => `${i === 0 ? 'M' : 'L'}${x(i).toFixed(2)},${y(getter(row)).toFixed(2)}`).join(' ');
  const gradientId = `area-${container.id}`;
  const shade = svgNode('linearGradient', {id: gradientId, x1: 0, x2: 0, y1: 0, y2: 1});
  shade.append(svgNode('stop', {'stop-color': '#69e5ce', 'stop-opacity': '.30'}),
               svgNode('stop', {offset: '1', 'stop-color': '#49bbba', 'stop-opacity': '.02'}));
  const defs = svgNode('defs');
  defs.append(shade);
  chart.append(defs);
  const primaryPath = path(primary);
  chart.append(svgNode('path', {d: `${primaryPath} L${xEnd},${margin.bottom} L${margin.left},${margin.bottom} Z`, fill: `url(#${gradientId})`}));
  if (!drawdown && curve.every(row => isNumber(row.benchmark))) {
    chart.append(svgNode('path', {d: path(row => row.benchmark), fill: 'none', stroke: '#9aacc4', 'stroke-width': '1.4', 'stroke-dasharray': '4 4', opacity: '.84'}));
  }
  chart.append(svgNode('path', {d: primaryPath, fill: 'none', stroke: '#7cf0da', 'stroke-width': '1.8', 'stroke-linejoin': 'round'}));
  const endY = y(primary(curve.at(-1)));
  chart.append(svgNode('circle', {cx: xEnd, cy: endY, r: 7, fill: '#7cf0da', opacity: '.26'}),
               svgNode('circle', {cx: xEnd, cy: endY, r: 3.5, fill: '#a6fff0'}));

  const cursor = svgNode('g', {visibility: 'hidden'});
  const vertical = svgNode('line', {y1: margin.top, y2: margin.bottom, class: 'chart-cross'});
  const horizontal = svgNode('line', {x1: margin.left, x2: xEnd, class: 'chart-cross'});
  const dot = svgNode('circle', {r: 4.4, fill: '#7cf0da', stroke: '#122830', 'stroke-width': 2});
  cursor.append(vertical, horizontal, dot);
  chart.append(cursor);
  const tooltip = element('div', undefined, 'chart-tooltip');
  tooltip.hidden = true;
  tooltip.setAttribute('aria-live', 'polite');
  container.replaceChildren(chart, tooltip);
  container.tabIndex = 0;
  container.setAttribute('aria-label', drawdown ? t('回撤图，使用左右方向键读数') : t('策略和基准净值图，使用左右方向键读数'));
  let hover = curve.length - 1;

  function showPoint(index) {
    hover = index;
    const row = curve[index];
    const atX = x(index);
    const atY = y(primary(row));
    vertical.setAttribute('x1', atX);
    vertical.setAttribute('x2', atX);
    horizontal.setAttribute('y1', atY);
    horizontal.setAttribute('y2', atY);
    dot.setAttribute('cx', atX);
    dot.setAttribute('cy', atY);
    cursor.setAttribute('visibility', 'visible');
    tooltip.replaceChildren(element('strong', row.date), element('div', drawdown ? t('回撤 {0}', percent(row.drawdown)) : t('策略 {0}', fixed(row.nav, 3))));
    if (!drawdown && isNumber(row.benchmark)) tooltip.append(element('div', t('基准 {0}', fixed(row.benchmark, 3))));
    tooltip.hidden = false;
    const maxLeft = Math.max(0, width - tooltip.offsetWidth);
    tooltip.style.left = `${Math.max(0, Math.min(maxLeft, atX + (atX > width / 2 ? -tooltip.offsetWidth - 8 : 9)))}px`;
  }

  container.onpointermove = event => {
    const offset = event.clientX - container.getBoundingClientRect().left;
    const fraction = (offset - margin.left) / Math.max(1, xEnd - margin.left);
    showPoint(Math.min(curve.length - 1, Math.max(0, Math.round(fraction * (curve.length - 1)))));
  };
  function hidePoint() {
    tooltip.hidden = true;
    cursor.setAttribute('visibility', 'hidden');
  }
  container.onpointerleave = hidePoint;
  container.onblur = hidePoint;
  container.onkeydown = event => {
    if (event.key === 'Escape') { hidePoint(); return; }
    if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
    event.preventDefault();
    const index = tooltip.hidden ? hover : hover + (event.key === 'ArrowLeft' ? -1 : 1);
    showPoint(Math.max(0, Math.min(index, curve.length - 1)));
  };
}

function renderMonths(container, monthly, annual) {
  if (!monthly.length) { empty(container, t('月度收益将在回测完成后显示')); return; }
  const years = new Map();
  for (const point of monthly) {
    const [year, month] = point.month.split('-');
    if (!years.has(year)) years.set(year, new Map());
    years.get(year).set(Number(month), point.return);
  }
  const table = element('table', undefined, 'heat');
  table.setAttribute('aria-label', annual ? t('每年与每月收益') : t('每月收益'));
  const heading = table.createTHead().insertRow();
  [t('年份'), ...Array.from({length: 12}, (_, index) => locale.month(index + 1)), ...(annual ? [t('区间合计')] : [])].forEach(label => {
    const cell = element('th', label);
    cell.scope = 'col';
    heading.append(cell);
  });
  const body = table.createTBody();
  for (const [year, months] of years) {
    const row = body.insertRow();
    const label = element('th', year);
    label.scope = 'row';
    row.append(label);
    for (let month = 1; month <= 12; month++) {
      const value = months.get(month);
      const cell = row.insertCell();
      cell.textContent = percent(value, true, 1);
      cell.className = direction(value);
      if (isNumber(value)) cell.title = t('{0}年{1}月 {2}', year, String(month).padStart(2, '0'), percent(value, true));
    }
    if (annual) {
      const value = [...months.values()].reduce((level, monthlyReturn) => level * (1 + monthlyReturn), 1) - 1;
      const cell = row.insertCell();
      cell.textContent = percent(value, true, 1);
      cell.className = `annual ${direction(value)}`;
    }
  }
  container.replaceChildren(table);
}

function tableOf(columns, rows) {
  const table = element('table', undefined, 'table');
  const head = table.createTHead().insertRow();
  for (const column of columns) {
    const label = element('th', column[0]);
    label.scope = 'col';
    head.append(label);
  }
  const body = table.createTBody();
  for (const data of rows) {
    const row = body.insertRow();
    for (const [, render, className] of columns) {
      const cell = row.insertCell();
      const value = render(data);
      if (className) cell.className = className;
      if (value instanceof Node) cell.append(value);
      else cell.textContent = value ?? '—';
    }
  }
  return table;
}

function renderReportTable() {
  const tab = app.reportTab;
  for (const item of $$('[data-report-tab]')) item.setAttribute('aria-pressed', String(item.dataset.reportTab === tab));
  const container = $('#report-table');
  const pager = $('#report-page');
  pager.replaceChildren();
  const rows = app.result?.[tab] ?? [];
  if (!rows.length) { empty(container, app.result ? t('这个区间没有这类记录') : t('回测完成后查看明细')); return; }
  const date = [t('交易日'), row => row.date, 'date'];
  const code = [t('代码'), row => row.code, 'num'];
  const side = [t('方向'), row => element('span', row.side === 'buy' ? t('买入') : t('卖出'), row.side === 'buy' ? 'up' : 'down')];
  const n = (label, key, digits = 0) => [label, row => number(row[key], digits), 'num'];
  const positions = [date, code, n(t('股数'), 'shares'), n(t('估值价'), 'price', 4), n(t('市值（元）'), 'value', 2), [t('权重'), row => percent(row.weight), 'num']];
  const signal = [t('信号日'), row => row.signal_date, 'date'];
  const columns = {
    holdings: positions, positions,
    trades: [date, signal, code, side, n(t('股数'), 'shares'), n(t('成交价'), 'price', 4), n(t('金额（元）'), 'amount', 2), n(t('费用（元）'), 'fee', 2)],
    unfilled: [date, signal, code, side, [t('未成交原因'), row => locale.explain(row.message || row.reason)]],
  }[tab];
  const totalPages = Math.ceil(rows.length / pageSize);
  app.page = Math.min(app.page, totalPages - 1);
  container.replaceChildren(tableOf(columns, rows.slice(app.page * pageSize, (app.page + 1) * pageSize)));
  if (totalPages > 1) {
    const previous = button(t('上一页'), 'button', () => { app.page--; renderReportTable(); });
    const next = button(t('下一页'), 'button', () => { app.page++; renderReportTable(); });
    previous.disabled = app.page === 0;
    next.disabled = app.page === totalPages - 1;
    pager.append(previous, element('span', t('{0} / {1} 页 · {2} 条', app.page + 1, totalPages, rows.length)), next);
  }
}

function renderData() {
  const dataset = active();
  if (!dataset) return;
  const entries = app.payload.datasets.map(current => {
    const tile = button('', 'dataset-item', () => selectData(current.id));
    tile.setAttribute('aria-pressed', String(current.id === dataset.id));
    const label = duplicateDataName(current) ? `${nameOf(current)} · ${current.id.slice(0, 8)}` : nameOf(current);
    tile.append(element('strong', label), element('span', t(sourceNames[current.source] ?? current.source), 'status-chip'),
                element('small', t('{0} 至 {1} · {2} 条', current.start || '—', current.end || '—', number(current.rows))));
    return tile;
  });
  $('#dataset-list').replaceChildren(...entries);
  $('#dataset-quality-name').textContent = `${nameOf(dataset)} · ${t(sourceNames[dataset.source] ?? dataset.source)}`;
  const report = dataset.report ?? {};
  const quality = $('#data-quality');
  setLink($('#export-cleaned-data'), `/api/data.csv?dataset=${encodeURIComponent(dataset.id)}`);
  const stats = element('dl', undefined, 'quality-grid');
  for (const [label, value] of [
    [t('行情记录'), dataset.rows], [t('股票代码'), dataset.codes.length], [t('覆盖交易日'), report.session_count],
    [t('去除重复行'), report.duplicate_rows], [t('样本内缺日'), report.missing_rows], [t('无成交记录'), report.no_trade_rows],
    [t('新增记录'), report.added_rows], [t('补充记录'), report.updated_rows], [t('市场截止日'), report.market_end_date],
  ]) {
    if (value === undefined) continue;
    const cell = element('div');
    cell.append(element('dt', label), element('dd', isNumber(value) ? number(value) : value));
    stats.append(cell);
  }
  quality.replaceChildren(stats);
  if (dataset.source === 'synthetic') quality.append(element('p', t('合成 CSV 供查看样本明细，请勿作为真实行情导入。'), 'notice'));
  const keys = Object.keys(report.missing_fields ?? {}).filter(key => report.missing_fields[key]);
  const visibleKeys = keys.slice(0, 8);
  if (report.reordered) quality.append(element('p', t('日期顺序已整理。')));
  if (visibleKeys.length) {
    const preview = visibleKeys.map(key => t('{0} {1} 条', key, number(report.missing_fields[key])));
    quality.append(element('p', t('字段缺失 · {0}{1}', preview.join(locale.separator()), keys.length > visibleKeys.length ? t(' 等 {0} 项', keys.length) : '')));
  }
  if (dataset.codes.length) quality.append(element('p', t('样本代码 · {0}', dataset.codes.join(locale.separator()))));
  for (const warning of report.warnings ?? []) quality.append(element('p', locale.explain(warning), 'notice'));
  if (report.missing_fields?.st > 0) {
    quality.append(element('p', t('价量规则可在「策略搭建」中显式取消剔除 ST 后运行。原模板仍须补齐历史 ST 标记。'), 'notice'));
  }
  $('#fetch-update-option').hidden = dataset.source === 'synthetic';
  $('#import-update-option').hidden = dataset.source === 'synthetic';
  if (dataset.source === 'synthetic') {
    $('#fetch-form').elements.update.checked = false;
    $('#import-form').elements.update.checked = false;
  }
}

function renderLibrary(resetScroll = false) {
  const all = app.payload?.templates;
  if (!all) return;
  $('#library-context').textContent = t('{0} 条公开策略 · 当前数据 {1}', all.length, nameOf(active()));
  const groups = $('#library-groups');
  if (!groups.childElementCount) {
    groups.append(...['', ...libraryGroups].map(group => {
      const item = button(t(group || '全部'), '', () => {
        app.libraryGroup = group;
        renderLibrary(true);
      });
      item.dataset.group = group;
      return item;
    }));
  }
  for (const item of $$('button', groups)) item.setAttribute('aria-pressed', String(item.dataset.group === app.libraryGroup));
  const query = $('#library-search').value.trim().toLowerCase();
  const matches = all.filter(template => {
    const search = locale.searchable(strategyCode(template.id), template.title, template.category, String(template.id));
    return (!app.libraryGroup || template.category === app.libraryGroup) && (!query || search.includes(query));
  });
  const list = $('#library-items');
  const detail = $('#library-detail');
  $('#library-count').textContent = t('{0} 条策略', matches.length);
  if (!matches.length) {
    empty(list, t('没有匹配的策略'));
    empty(detail, t('更换筛选条件后可查看策略详情。'));
    return;
  }
  const template = matches.find(item => item.id === app.libraryId) ?? matches[0];
  app.libraryId = template.id;
  const scroll = resetScroll ? 0 : list.scrollTop;
  list.replaceChildren(...matches.map(item => {
    const row = button('', 'library-item', () => {
      app.libraryId = item.id;
      for (const entry of $$('button', list)) entry.setAttribute('aria-pressed', String(entry === row));
      renderLibraryDetail(detail, item);
    });
    row.setAttribute('aria-pressed', String(item.id === template.id));
    const flag = element('span', undefined, `library-dot ${item.available ? 'available' : ''}`);
    flag.title = item.available ? t('当前数据可回测') : t('当前数据缺字段');
    flag.setAttribute('role', 'img');
    flag.setAttribute('aria-label', flag.title);
    row.append(element('span', strategyCode(item.id), 'library-code'), element('span', t(item.title), 'library-item-name'), flag);
    return row;
  }));
  list.scrollTop = scroll;
  renderLibraryDetail(detail, template);
}

function definitionGrid(items) {
  const list = element('dl', undefined, 'library-stats');
  for (const [label, value] of items) {
    const cell = element('div');
    cell.append(element('dt', label), element('dd', value));
    list.append(cell);
  }
  return list;
}

function librarySection(title) {
  const section = element('section', undefined, 'library-section');
  section.append(element('h3', title));
  return section;
}

function renderLibraryDetail(container, template) {
  const banner = element('header', undefined, 'library-banner');
  const heading = element('div', undefined, 'library-heading');
  const title = element('div');
  title.append(element('span', `${strategyCode(template.id)} · ${t(template.category)}`, 'library-code'), element('h2', t(template.title)));
  const label = template.available ? t('当前数据可回测') : t('当前数据不足');
  heading.append(title, element('span', label, `status-chip ${template.available ? '' : 'warning'}`));
  const dataset = active();
  const actions = element('div', undefined, 'library-actions');
  const run = button(t('用当前数据回测'), 'button primary', () => requestLibraryRun(template.id, dataset.id));
  run.prepend(icon('play'));
  run.disabled = app.libraryRunning || app.dataPending || !template.available;
  actions.append(run);
  if (dataset.id !== 'demo') {
    const useDemo = button(t('用合成示例回测'), 'button', () => requestLibraryRun(template.id, 'demo'));
    useDemo.disabled = app.libraryRunning || app.dataPending;
    actions.append(useDemo);
  }
  const url = communityURL(template);
  if (url) {
    const link = element('a', t(template.source ? '打开策略出处' : '打开社区原帖'), 'button');
    link.href = url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.append(icon('external'));
    actions.append(link);
  }
  const copy = button(t('复制 Agent 任务'), 'button', () => copyLocal(agentTask(template, dataset), t('Agent 任务已复制。')));
  copy.prepend(icon('copy'));
  actions.append(copy);
  const availability = template.available
    ? t('将按原模板设置回测 {0}。具体区间仍须通过历史字段校验。', nameOf(dataset))
    : t('{0}缺少 {1}，补齐后可用当前数据回测。', nameOf(dataset), template.missing?.map(key => t(key)).join(locale.separator()) || t('可用的历史截面'));
  banner.append(heading, actions, element('p', availability, template.available ? 'library-state' : 'notice'));
  banner.append(definitionGrid([
    [t('模拟本金'), t('¥{0}', number(template.capital))], [t('最多持有'), t(template.codes ? '{0} 只 ETF' : '{0} 只', number(template.slots))],
    [t('保留名次'), t('前 {0} 名', number(template.keep))], [t('调仓'), locale.schedule(template.rebalance)],
  ]));

  const rules = librarySection(t('策略规则'));
  const conditions = element('dl', undefined, 'library-rules');
  for (const [key, value] of ruleEntries(template)) conditions.append(element('dt', key), element('dd', value));
  rules.append(conditions);

  const inputs = librarySection(t('数据要求'));
  if (template.required_fields?.length) {
    const fields = element('div', undefined, 'library-fields');
    fields.append(...template.required_fields.map(key => element('code', key, 'field-chip')));
    inputs.append(fields);
  }
  if (template.codes) {
    inputs.append(element('p', t('想复现下面的成绩，在数据页拉取这 {0} 只 ETF，交易日数填 3200，再把开始日期设成 2019-09-02、结束日期设成 2026-12-21：{1}', template.codes.length, template.codes.join(', ')), 'library-state'));
  } else if (typeof template.can_fetch === 'boolean') {
    const needed = template.unsupported_fields?.join(locale.separator());
    inputs.append(element('p', template.can_fetch
      ? t('单日筛选的字段可按指定股票篮子取数。')
      : t('单日直取尚缺 {0}，请先补齐字段。', needed || t('部分字段')), 'library-state'));
  }
  inputs.append(element('p', t('单日筛选只看一个收盘日。历史回测需要覆盖信号日的历史字段，使用次日开盘模拟成交。'), 'subtle'));

  const notes = template.community?.notes;
  const history = librarySection(notes ? t('公开历史回测') : t('社区已发表的历史结果'));
  history.append(element('p', notes
    ? t('以下为历史回测，已扣成本，不是实盘。本机模拟以你选的数据集和区间为准。')
    : t('以下为社区发表的研究结果。本机模拟以你选的数据集和区间为准。'), 'subtle'));
  if (template.community?.periods?.length) {
    const table = element('div', undefined, 'table-scroll history-table');
    const rate = value => element('span', value, direction(Number.parseFloat(String(value).replace('−', '-'))));
    table.append(tableOf([
      [t('区间'), period => t(period.name)], [t('起止日期'), period => t('{0} 至 {1}', ...period.range.split(' 至 ')), 'history-range'],
      [t('年化收益'), period => rate(period.annual), 'num'], [t('最大回撤'), period => rate(period.drawdown), 'num'],
    ], template.community.periods));
    history.append(table);
    if (template.community.checks) history.append(element('p', locale.checks(template.community.checks), 'library-checks'));
    if (notes) for (const note of notes) history.append(element('p', t(note), 'notice'));
    else history.append(element('p', t('入选策略须在研究、验证、留出三段的年化收益均为正。留出段参与了筛选，无法再作独立验证。'), 'notice'));
  } else {
    history.append(element('p', t('当前安装包未提供这条策略的历史表，可打开原帖查看。'), 'subtle'));
  }
  container.replaceChildren(banner, rules, inputs, history, dailyExperiment(template.id));
}

// A synthetic one-day sample depends only on the template, not the display language.
const dailySamples = new Map();
function dailySample(id) {
  if (!dailySamples.has(id)) {
    const pending = api(`/api/demo?strategy=${id}`).catch(error => {
      dailySamples.delete(id);
      throw error;
    });
    dailySamples.set(id, pending);
  }
  return dailySamples.get(id);
}

function dailyExperiment(id) {
  const details = element('details', undefined, 'library-section daily-screen');
  const content = element('div', undefined, 'daily-output');
  details.append(element('summary', t('看一天的选股过程 · 合成样本')), content);
  let fetched = false;
  details.addEventListener('toggle', async () => {
    if (!details.open || fetched) return;
    fetched = true;
    content.replaceChildren(element('p', t('正在计算当天的合成截面…'), 'subtle'));
    try {
      const result = await dailySample(id);
      if (!details.isConnected) return;
      const selected = result.selected ?? [];
      const codes = selected.slice(0, 6).map(item => t('第 {0} 名 {1}', item.rank, item.code)).join(' · ');
      content.replaceChildren(
        element('p', t('{0} 合成截面，仅展示筛选排名。', result.date), 'subtle'),
        definitionGrid([[t('样本'), number(result.input_rows)], [t('入池'), number(result.pool_size)], [t('符合条件'), number(result.eligible)], [t('入选'), number(selected.length)]]),
        element('p', result.sizing_note
          ? codes || t('没有入选的合成代码')
          : t('{0} · 空余 {1} 个名额', codes || t('没有入选的合成代码'), number(result.cash_slots)), 'library-checks'),
      );
      if (result.sizing_note) content.append(element('p', t(result.sizing_note), 'subtle'));
    } catch (error) {
      if (details.isConnected) content.replaceChildren(element('p', locale.explain(error.message), 'notice'));
      fetched = false;
    }
  });
  return details;
}

function requestLibraryRun(id, datasetId) {
  if (app.libraryRunning || app.dataPending) return;
  const config = configSnapshot();
  if (app.cleanConfig && configFingerprint(config) !== configFingerprint(app.cleanConfig)) {
    openStrategyDialog({id, datasetId, draft: {dataset: active().id, config}});
    return;
  }
  return runLibraryTemplate(id, datasetId);
}

async function runLibraryTemplate(id, datasetId) {
  if (app.libraryRunning || app.dataPending) return;
  app.libraryRunning = true;
  renderLibrary();
  try {
    if (active()?.id !== datasetId && !await loadData(datasetId)) return;
    const template = app.payload.templates.find(item => item.id === id);
    if (!template?.available) throw new Error(t('当前数据缺少 {0}。', template?.missing?.map(key => t(key)).join(locale.separator()) || t('可用的历史截面')));
    writeConfig({template: id});
    clearBacktest();
    markChanged();
    showView('workspace');
    renderResult();
    updateRunButton();
    await runBacktest();
  } catch (error) { toast(error.message, true); }
  finally {
    app.libraryRunning = false;
    if (app.currentView === 'library') renderLibrary();
  }
}

function agentTask(template, dataset) {
  return [
    t('在 Vibe-Quant V1.4 仓库根目录复核 {0} {1}，本地策略编号 {2}。', strategyCode(template.id), t(template.title), template.id),
    `python3 -m vibe_quant backtest --strategy ${template.id} --data ${dataset.id}`,
    t('使用{0}。如果历史字段缺失，请列出缺项并停止，不更换数据集。', t(sourceNames[dataset.source] ?? '本机数据')),
    t(template.source
      ? '请核对信号与成交的日期、排名和仓位、交易费用及最大回撤。若与公开历史回测对照，请说明样本和区间差异，并指出标的是事后挑选的这一点的影响。'
      : '请核对信号与成交的日期、选股和留仓规则、交易费用及最大回撤。若与社区结果对照，请说明样本和区间差异，并指出留出段参与筛选的影响。'),
  ].join('\n');
}

function reportSummary(result, context) {
  const {template, config, source} = context;
  const summary = result.summary;
  const title = template ? `${strategyCode(template.id)} ${t(template.title)}` : t('自定义组合');
  const rules = template
    ? t('使用 {0} 的筛选与排序规则', strategyCode(template.id))
    : t('自定义 {0} 项筛选和 {1} 项排序，{2}，上市最少 {3} 个交易日', config.filters.length, config.ranks.length, config.exclude_st ? t('剔除 ST') : t('关闭 ST 过滤'), config.min_age);
  const frequency = Object.hasOwn(frequencyNames, config.frequency) ? t(frequencyNames[config.frequency]) : t('每 {0} 个交易日', config.frequency);
  const options = [
    !template && config.industries.length ? t('只选这些行业：{0}。', config.industries.map(name => t(name)).join(locale.separator())) : '',
    config.reweight && config.sizing !== 'epo' ? t('调仓时重新等权。') : '',
    config.sizing === 'picks' ? t('资金按选出的只数等分。') : '',
    config.sizing === 'epo' ? t('资金按 EPO 算出的仓位分配，每次调仓都调到新仓位。') : '',
    config.retry_sells ? t('清仓没卖完的，每个交易日接着卖。') : '',
  ].filter(Boolean).join(locale.tag.startsWith('zh') ? '' : ' ');
  return [
    t('Vibe-Quant V1.4 本机模拟 · {0}', title),
    t('来源 {0}，区间 {1} 至 {2}。', t(sourceNames[source] ?? '本机数据'), result.start, result.end),
    t('{0}。最多持有 {1} 只，保留前 {2} 名，{3}调仓。', rules, config.slots, config.keep, frequency),
    ...(options ? [options] : []),
    t('交易费用 ¥{0}，佣金率 {1}，最低佣金 ¥{2}，卖出印花税 {3}，滑点 {4}。', number(summary.fees, 2), percent(config.commission, false, 4), number(config.min_fee, 2), percent(config.stamp, false, 4), percent(config.slippage, false, 4)),
    t('累计收益 {0}，年化收益 {1}，最大回撤 {2}。', percent(summary.total_return, true), percent(summary.annual_return, true), percent(summary.max_drawdown)),
    t('结果仅适用于本次样本和参数。数据覆盖、交易成本及市场阶段都会影响结果。模拟表现不代表未来收益。'),
  ].join('\n');
}

async function copyLocal(text, message) {
  try {
    if (!navigator.clipboard?.writeText) throw new Error(t('剪贴板不可用'));
    await navigator.clipboard.writeText(text);
  } catch {
    const focused = document.activeElement;
    const buffer = element('textarea', undefined, 'clipboard-scratch');
    buffer.value = text;
    document.body.append(buffer);
    buffer.select();
    try {
      if (!document.execCommand('copy')) throw new Error(t('剪贴板不可用'));
    } catch {
      toast(t('浏览器无法写入剪贴板。'), true);
      return;
    } finally {
      buffer.remove();
      focused?.focus({preventScroll: true});
    }
  }
  toast(message);
}

function factorGroup(group) {
  return group === '成交' ? t('现价与成交') : t(group);
}

function renderFactors(rebuild = false) {
  const factors = app.payload?.factors ?? [];
  const select = $('#factor-group');
  if (rebuild) {
    const current = select.value;
    const groups = [...new Set(factors.map(factor => factor.group))].sort((first, second) => factorGroup(first).localeCompare(factorGroup(second), locale.tag));
    select.replaceChildren(option('', t('全部分类')), ...groups.map(group => option(group, factorGroup(group))));
    if (groups.includes(current)) select.value = current;
  }
  const status = $('#factor-availability').value;
  const query = $('#factor-search').value.trim().toLowerCase();
  const matches = factors.filter(factor => (
    (!query || locale.searchable(factor.key, factor.label, factor.description, factor.group).includes(query)) &&
    (!select.value || factor.group === select.value) && (!status || factor.available === (status === 'yes'))
  ));
  const dataset = active();
  if (dataset) $('#factor-context').textContent = t('{0} · {1} 个可用因子', nameOf(dataset), factors.filter(factor => factor.available).length);
  const container = $('#factor-table');
  if (!matches.length) { empty(container, t('没有匹配的因子')); return; }
  container.replaceChildren(tableOf([
    [t('因子字段'), factor => {
      const name = element('div');
      name.append(element('strong', t(factor.label)), element('span', factor.key, 'factor-key'));
      return name;
    }],
    [t('分类'), factor => factorGroup(factor.group)],
    [t('状态'), factor => element('span', factor.available ? t('可用') : t('缺数据'), `status-chip ${factor.available ? '' : 'warning'}`)],
    [t('窗口（交易日）'), factor => factor.window || '—', 'num'],
    [t('说明'), factor => t(factor.description)],
    [t('操作'), factor => {
      const add = button(t('加入排序'), 'button link-button', () => {
        if (controls.template.value !== '0') {
          controls.template.value = '0';
          applyTemplate();
          toast(t('已切换到自定义组合。'));
        }
        if (!app.ranks.some(rank => rank.key === factor.key)) app.ranks.push({key: factor.key, direction: 'asc', weight: 1});
        renderRuleInputs();
        $('#rank-details').open = true;
        markChanged();
        showView('workspace');
      });
      add.disabled = !factor.available;
      return add;
    }],
  ], matches));
}

function renderStrategies() {
  const list = $('#saved-strategies');
  const strategies = app.payload?.strategies ?? [];
  if (!strategies.length) { empty(list, t('还没有保存策略')); return; }
  list.replaceChildren(...strategies.map(saved => {
    const entry = element('div', undefined, 'saved-item');
    entry.append(element('strong', saved.name), button(t('载入'), 'button', async () => {
      try {
        if (!await applyStrategy(saved)) return;
        $('#strategy-dialog').close();
        toast(saved.dataset ? t('策略与原数据集已载入。') : t('策略已载入，请核对当前数据集与日期。'));
      } catch (error) { toast(error.message, true); }
    }));
    return entry;
  }));
}

function openStrategyDialog(pending = null) {
  app.pendingLibraryRun = pending;
  const note = $('#strategy-draft-note');
  note.hidden = !pending;
  if (pending) {
    note.textContent = t('当前策略有未保存修改。可保留草稿，或保存后运行 {0}。', strategyCode(pending.id));
    $('#save-strategy-form').reset();
  }
  $('#strategy-save-error').hidden = true;
  $('#keep-strategy-draft').hidden = !pending;
  $('#saved-strategies').hidden = Boolean(pending);
  $('#save-strategy-action').textContent = pending ? t('保存后运行') : t('保存');
  renderStrategies();
  $('#strategy-dialog').showModal();
}

function download(name, content, type) {
  const url = URL.createObjectURL(new Blob([content], {type}));
  const link = element('a');
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function selectData(id) {
  if (!id || id === active()?.id) return;
  try {
    if (await loadData(id)) toast(t('数据集已切换，回测区间已重置。'));
  } catch (error) { toast(error.message, true); }
}

async function applyStrategy(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error(t('请选择 JSON 策略配置。'));
  const config = 'config' in value ? value.config : value;
  normalizeConfig(config);
  if (value.dataset && value.dataset !== active()?.id && 'config' in value) {
    try {
      if (!await loadData(value.dataset, false)) return false;
    } catch (error) { throw new Error(t('无法载入策略指定的数据集。{0}', locale.explain(error.message))); }
  }
  writeConfig(config);
  markChanged();
  return true;
}

async function uploadConfig(file) {
  if (!file) return;
  if (file.size > 256 * 1024) throw new Error(t('配置文件不能超过 256 KB。'));
  if (await applyStrategy(JSON.parse(await file.text()))) toast(t('配置已载入，请运行回测。'));
}

function renderDataAction(action) {
  const isFetch = action.form.id === 'fetch-form';
  const label = action.disabled
    ? (isFetch ? t('正在拉取行情') : t('正在检查 CSV'))
    : (isFetch ? t('联网拉取') : t('导入或补充'));
  $('span', action).textContent = label;
}

async function submitData(event, route, build) {
  event.preventDefault();
  const dataForm = event.currentTarget;
  const action = $('button[type="submit"]', dataForm);
  action.disabled = true;
  renderDataAction(action);
  try {
    const payload = await build(dataForm.elements);
    const response = await api(route, payload);
    if (await loadData(response.dataset.id)) toast(t('本机数据已保存，可查看清洗报告。'));
  } catch (error) { toast(error.message, true); }
  finally {
    action.disabled = false;
    renderDataAction(action);
  }
}

// Keep the keyboard order in sync when the workspace tabs wrap below the contact links.
const stackedHeader = matchMedia('(max-width: 1179px)');
const phoneHeader = matchMedia('(max-width: 760px)');
function syncHeaderOrder() {
  const tabs = $('.navigation');
  const context = $('.topbar-context');
  const picker = $('.language-picker');
  const links = $('.site-links');
  if (phoneHeader.matches !== (picker.nextElementSibling === links)) {
    const [left, right] = phoneHeader.matches ? [picker, links] : [links, picker];
    if (right.contains(document.activeElement)) right.before(left);
    else left.after(right);
  }
  const [first, second] = stackedHeader.matches ? [context, tabs] : [tabs, context];
  if (first.nextElementSibling === second) return;
  // Move only the group without focus so resizing does not interrupt keyboard navigation.
  if (second.contains(document.activeElement)) second.before(first);
  else first.after(second);
}
syncHeaderOrder();
stackedHeader.addEventListener('change', syncHeaderOrder);
phoneHeader.addEventListener('change', syncHeaderOrder);

for (const nav of $$('[data-view]')) nav.addEventListener('click', () => showView(nav.dataset.view));
window.addEventListener('hashchange', () => showView(location.hash.slice(1), false));
$('#active-dataset').addEventListener('change', event => selectData(event.target.value));
runButton.addEventListener('click', () => runBacktest());
mobileRun.addEventListener('click', () => runBacktest());
form.addEventListener('submit', event => { event.preventDefault(); runBacktest(); });
form.addEventListener('input', markChanged);
controls.template.addEventListener('change', applyTemplate);
controls.stamp.addEventListener('input', noteStamp);
controls.frequency.addEventListener('change', () => { $('#frequency-custom').hidden = controls.frequency.value !== 'custom'; });
controls.exclude_st.addEventListener('change', renderTemplate);
controls.sizing.addEventListener('change', syncSizing);
for (const input of $$('input[name="boards"]', form)) input.addEventListener('change', () => {
  if (!input.checked) return;
  // ETF 不能和股票板块放在一起
  for (const other of $$('input[name="boards"]', form)) {
    if ((other.value === 'etf') !== (input.value === 'etf')) other.checked = false;
  }
  syncStamp();
  renderIndustries();
  renderTemplate();
});
$('#add-filter').addEventListener('click', () => { app.filters.push({key: 'close', op: '>', value: 3}); renderRuleInputs(); markChanged(); });
$('#add-rank').addEventListener('click', () => {
  const added = app.payload?.factors.find(factor => factor.available && !app.ranks.some(rank => rank.key === factor.key));
  app.ranks.push({key: added?.key || 'bias20', direction: 'asc', weight: 1});
  renderRuleInputs();
  markChanged();
});
for (const item of $$('[data-chart-mode]')) item.addEventListener('click', () => { app.mode = item.dataset.chartMode; renderCharts(); });
for (const item of $$('[data-report-tab]')) item.addEventListener('click', () => { app.reportTab = item.dataset.reportTab; app.page = 0; renderReportTable(); });
$('#library-search').addEventListener('input', () => renderLibrary(true));
for (const selector of ['#factor-search', '#factor-group', '#factor-availability']) $(selector).addEventListener('input', () => renderFactors());
$('#my-strategies').addEventListener('click', () => openStrategyDialog());
const strategyDialog = $('#strategy-dialog');
for (const selector of ['#close-strategies', '#keep-strategy-draft']) $(selector).addEventListener('click', () => strategyDialog.close());
strategyDialog.addEventListener('close', () => { if (!strategyDialog.open) app.pendingLibraryRun = null; });
$('#save-strategy-form').addEventListener('submit', async event => {
  event.preventDefault();
  if (!app.payload) return;
  const save = event.currentTarget;
  const action = $('#save-strategy-action');
  const pending = app.pendingLibraryRun;
  const draft = pending?.draft ?? {dataset: active().id, config: configSnapshot()};
  const alert = $('#strategy-save-error');
  alert.hidden = true;
  action.disabled = true;
  try {
    const response = await api('/api/strategy', {name: save.elements.name.value, ...draft});
    app.payload.strategies.push(response.strategy);
    if (active()?.id === draft.dataset) app.cleanConfig = draft.config;
    save.reset();
    renderStrategies();
    toast(t('策略已保存到本机。'));
    if (pending && app.pendingLibraryRun === pending && strategyDialog.open) {
      strategyDialog.close();
      await runLibraryTemplate(pending.id, pending.datasetId);
    }
  } catch (error) {
    if (strategyDialog.open) {
      alert.textContent = locale.explain(error.message);
      alert.hidden = false;
    } else toast(error.message, true);
  }
  finally { action.disabled = false; }
});
$('#load-config').addEventListener('click', () => $('#config-file').click());
$('#config-file').addEventListener('change', async event => {
  const input = event.target;
  try { await uploadConfig(input.files[0]); }
  catch (error) { toast(error instanceof SyntaxError ? t('配置文件须为有效 JSON。') : error.message, true); }
  finally { input.value = ''; }
});
$('#export-config').addEventListener('click', () => {
  if (active()) download(t('Vibe-Quant-策略配置.json'), JSON.stringify({dataset: active().id, config: readConfig()}, null, 2), 'application/json');
});
$('#export-report-json').addEventListener('click', () => {
  if (app.result) download(t('Vibe-Quant-回测报告.json'), JSON.stringify(app.result, null, 2), 'application/json');
});
$('#export-report-csv').addEventListener('click', () => {
  if (!app.result) return;
  const columns = ['date', 'nav', 'benchmark', 'drawdown', 'equity', 'cash'];
  const rows = app.result.curve.map(row => columns.map(key => row[key] ?? '').join(','));
  download(t('Vibe-Quant-净值曲线.csv'), [columns.join(','), ...rows].join('\r\n'), 'text/csv;charset=utf-8');
});
$('#copy-report-summary').addEventListener('click', () => {
  if (app.result && app.resultContext && !app.dirty && !app.running) {
    copyLocal(reportSummary(app.result, app.resultContext), t('讨论摘要已复制。'));
  }
});
$('#fetch-form').elements.update.addEventListener('change', event => {
  if (event.target.checked && active()) $('#fetch-form').elements.codes.value = active().codes.slice(0, 20).join(', ');
});
$('#fetch-form').addEventListener('submit', event => submitData(event, '/api/fetch', inputs => {
  const codes = inputs.codes.value.split(/[\s,，、]+/).filter(Boolean);
  if (!codes.length || codes.length > 20 || codes.some(code => !/^\d{6}$/.test(code))) throw new Error('请输入 1 到 20 个六位沪深 A 股或 ETF 代码。');
  const payload = {codes, count: Number(inputs.count.value)};
  if (inputs.update.checked && active()?.source !== 'synthetic') payload.previous = active()?.id;
  return payload;
}));
$('#import-form').addEventListener('submit', event => submitData(event, '/api/import', async inputs => {
  const dataset = active();
  const previous = inputs.update.checked && dataset?.source !== 'synthetic' ? dataset?.id : undefined;
  const file = inputs.file.files[0];
  const name = inputs.name.value.trim() || file?.name.replace(/\.csv$/i, '') || 'CSV 导入';
  if (file?.size > 8 * 1024 * 1024) throw new Error('CSV 文件不能超过 8 MB。');
  const text = file ? await file.text() : inputs.text.value;
  if (!text.trim()) throw new Error('请选择 CSV 文件或粘贴有内容的 CSV。');
  const payload = {text, name};
  if (previous) payload.previous = previous;
  return payload;
}));

const chartResize = new ResizeObserver(() => renderCharts());
chartResize.observe($('#work-chart'));
chartResize.observe($('#report-chart'));

function refreshCSVName() {
  const input = $('#import-form').elements.file;
  $('#csv-name').textContent = input.files[0]?.name || t('未选择文件');
}

function refreshLanguage() {
  const note = $('#toast');
  if (toastError && !note.hidden) note.textContent = locale.explain(toastError);
  else note.hidden = true;
  refreshCSVName();
  document.querySelectorAll('.data-form button[type="submit"]').forEach(renderDataAction);
  updateRunButton();
  if (!app.payload) return;

  // Existing data, identifiers and backtest results remain in their original representation.
  const expanded = $('.daily-screen')?.open;
  populateDatasets();
  populateOptions();
  renderTemplate();
  refreshRuleLabels();
  renderData();
  $('#library-groups').replaceChildren();
  renderLibrary();
  if (expanded && $('.daily-screen')) $('.daily-screen').open = true;
  renderFactors(true);
  renderStrategies();
  renderResult();
}

$('#import-form').elements.file.addEventListener('change', refreshCSVName);
locale.onChange(refreshLanguage);

async function start() {
  showView(location.hash.slice(1) || 'workspace', false);
  renderMetrics();
  try {
    await loadData('demo');
    writeConfig({start: '2022-01-03', end: active().end});
    if (app.currentView === 'workspace') await runBacktest(true);
  } catch (error) {
    app.issue = error.message;
    $('#workspace-context').textContent = t('本机数据载入失败');
    renderResultStatus();
    toast(error.message, true);
  }
}

start();
