import assert from 'node:assert/strict';
import {test} from 'node:test';
import market from '../api/market.mjs';
import refresh from '../api/market-refresh.mjs';
import {refreshLocalMarket} from '../web-demo/server/market-worker.mjs';
import {currentSnapshot, decide, readCalendar, readHeadlines, readTrend} from '../web-demo/server/market.mjs';

const minute = 60_000;
const now = Date.parse('2026-12-10T13:30:00Z');
const timestamp = time => new Date(time).toISOString().slice(0, 19);
const prices = {
  meta: {symbol: 'XAU/USD', interval: '1min'},
  values: Array.from({length: 61}, (_, i) => ({datetime: timestamp(now - i * minute), close: String(3200 - i)})),
};
const release = {Event: 'CPI', Country: 'United States', Importance: 3, DateSpan: '0'};
const article = {id: 1, title: 'Gold rises as Treasury yields fall', description: 'Recent move', date: timestamp(now - minute)};

test('ignores the forming candle, then rejects gaps and stale data', () => {
  prices.values[0].close = '9000';
  const trend = readTrend(prices, now);
  assert.deepEqual(trend, {direction: 'UP', candleClosedAt: now, close: 3199});
  assert.equal(readTrend({...prices, values: prices.values.filter((_, i) => i !== 10)}, now), null);
  assert.equal(readTrend({...prices, values: prices.values.slice(4)}, now), null);
});

test('requires valid news and calendar, and expires bias before a release', () => {
  const trend = readTrend(prices, now);
  const headlines = readHeadlines([article, {...article, id: 2, date: timestamp(now + minute)}], now);
  const analysis = {bias: 'UP', summary: 'Imbal hasil turun.'};
  const upcoming = readCalendar([{...release, Date: timestamp(now + 31 * minute)}], now);
  assert.equal(headlines.length, 1);
  assert.equal(decide(trend, null, analysis, headlines, now).reason, 'CALENDAR_UNAVAILABLE');
  assert.equal(decide(trend, upcoming, null, headlines, now).reason, 'NEWS_UNAVAILABLE');
  assert.equal(decide(trend, upcoming, {...analysis, bias: 'DOWN'}, headlines, now).decision, 'WAIT');
  const signal = decide(trend, upcoming, analysis, headlines, now);
  assert.equal(signal.decision, 'BUY');
  assert.equal(signal.expiresAt, now + minute);
  assert.equal(currentSnapshot(signal, now + minute).reason, 'STALE');
  assert.equal(readCalendar([{...release, Date: 'invalid'}], now), null);
  const active = readCalendar([{...release, Date: timestamp(now - 5 * minute)}], now);
  assert.equal(decide(trend, active, analysis, headlines, now).reason, 'HIGH_IMPACT');
});

function response() {
  return {setHeader() {}, status(code) { this.code = code; return this; }, json(body) { this.body = body; return this; }};
}

test('scheduled refresh writes an independent snapshot; public reads never refresh', async t => {
  const env = {...process.env};
  t.after(() => { process.env = env; });
  Object.assign(process.env, {
    CRON_SECRET: 'fixture-secret', TWELVE_DATA_API_KEY: 'fixture', TRADING_ECONOMICS_API_KEY: 'fixture',
    OPENAI_API_KEY: 'fixture', UPSTASH_REDIS_REST_URL: 'https://redis.example', UPSTASH_REDIS_REST_TOKEN: 'fixture',
    MARKET_AI_PROVIDER: 'openai',
  });
  const clock = Math.floor(Date.now() / minute) * minute;
  const storage = new Map();
  let assessments = 0;
  let localAssessments = 0;
  let managedAssessments = 0;
  let localIncomplete = false;
  t.mock.method(globalThis, 'fetch', async (url, init) => {
    const address = new URL(url);
    if (address.hostname === 'redis.example') {
      const [command, key, value, option] = JSON.parse(init.body);
      if (command === 'EVAL') {
        const [, , , lease, snapshot, token, payload] = JSON.parse(init.body);
        if (storage.get(lease) !== token) return Response.json({result: 0});
        storage.set(snapshot, payload);
        storage.delete(lease);
        return Response.json({result: 1});
      }
      if (command === 'GET') return Response.json({result: storage.get(key) ?? null});
      if (option === 'NX' && storage.has(key)) return Response.json({result: null});
      storage.set(key, value);
      return Response.json({result: 'OK'});
    }
    if (address.hostname === 'api.twelvedata.com') return Response.json({...prices,
      values: prices.values.map((bar, i) => ({...bar, datetime: timestamp(clock - i * minute)}))});
    if (address.pathname.startsWith('/calendar/')) return Response.json([]);
    if (address.pathname === '/news') return Response.json([{...article, date: timestamp(clock - minute)}]);
    if (address.pathname === '/api/chat') {
      localAssessments++;
      const request = JSON.parse(init.body);
      assert.equal(request.think, true);
      assert.equal(request.model, 'qwen3:4b');
      if (localIncomplete) return Response.json({done: true, done_reason: 'length', message: {thinking: 'Internal reasoning'}});
      return Response.json({done: true, done_reason: 'stop', message: {
        thinking: 'Internal reasoning', content: JSON.stringify({bias: 'UP', summary: 'Imbal hasil turun.'}),
      }});
    }
    if (address.hostname === 'openrouter.ai') {
      managedAssessments++;
      const request = JSON.parse(init.body);
      assert.equal(request.model, 'qwen/qwen3.6-27b');
      assert.equal(request.provider.require_parameters, true);
      assert.equal(request.reasoning.enabled, true);
      return Response.json({choices: [{finish_reason: 'stop', message: {
        content: JSON.stringify({bias: 'UP', summary: 'Imbal hasil turun.'}),
      }}]});
    }
    assert.equal(address.hostname, 'api.openai.com');
    assessments++;
    return Response.json({status: 'completed', output: [{type: 'message', content: [
      {type: 'output_text', text: JSON.stringify({bias: 'UP', summary: 'Imbal hasil turun.'})},
    ]}]});
  });
  const unauthorized = await refresh({method: 'GET', headers: {}}, response());
  assert.equal(unauthorized.code, 401);
  const before = await market({method: 'GET'}, response());
  assert.equal(before.body.reason, 'NO_SNAPSHOT');
  assert.equal(assessments, 0);
  const request = {method: 'POST', headers: {authorization: 'Bearer fixture-secret'}};
  const updated = await refresh(request, response());
  assert.equal(updated.body.decision, 'BUY');
  assert.equal((await refresh(request, response())).code, 202);
  assert.equal((await market({method: 'GET'}, response())).body.decision, 'BUY');
  assert.equal(assessments, 1);

  assert.equal((await refreshLocalMarket()).status, 'SKIPPED');
  for (const key of storage.keys()) if (key.endsWith(':lease')) storage.delete(key);
  delete process.env.OPENAI_API_KEY;
  delete process.env.OLLAMA_MODEL;
  assert.equal((await refreshLocalMarket()).decision, 'BUY');
  const local = (await market({method: 'GET'}, response())).body;
  assert.equal(local.news.model, 'qwen3:4b');
  assert.ok(!JSON.stringify(local).includes('Internal reasoning'));
  assert.equal((await refreshLocalMarket()).decision, 'BUY');
  assert.equal(localAssessments, 1);
  for (const key of storage.keys()) if (key.includes(':news:')) storage.delete(key);
  localIncomplete = true;
  assert.equal((await refreshLocalMarket()).reason, 'NEWS_UNAVAILABLE');
  assert.equal((await market({method: 'GET'}, response())).body.decision, 'WAIT');

  process.env.MARKET_AI_PROVIDER = 'openrouter';
  delete process.env.OPENROUTER_API_KEY;
  assert.equal((await refresh(request, response())).body.reason, 'NOT_CONFIGURED');
  process.env.OPENROUTER_API_KEY = 'fixture';
  assert.equal((await refresh(request, response())).body.decision, 'BUY');
  assert.equal((await market({method: 'GET'}, response())).body.news.model, 'qwen/qwen3.6-27b');
  assert.equal(managedAssessments, 1);
  assert.equal(assessments, 1);
});
