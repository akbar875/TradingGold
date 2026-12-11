import assert from 'node:assert/strict';
import {test} from 'node:test';
import handler from '../api/tradingview-signal.mjs';
import {evaluateMarket} from '../web-demo/server/tradingview-signal.mjs';

const minute = 60_000;
const now = Date.parse('2026-12-11T08:20:00Z');

function feed(end, move) {
  let close = 3700;
  const candles = Array.from({length: 241}, (_, i) => {
    close += move(i);
    return {time: new Date(end - (241 - i) * minute).toISOString(), complete: true,
      bid: {c: String(close - 0.1)}, ask: {c: String(close + 0.1)}};
  });
  return {instrument: 'XAU_USD', granularity: 'M1', candles};
}

test('returns one reproducible plan for each qualifying direction and ignores the forming candle', () => {
  const trend = feed(now, () => 1);
  trend.candles.push({time: new Date(now).toISOString(), complete: false, bid: {c: '9000'}, ask: {c: '9001'}});
  const buy = evaluateMarket(trend, now);
  assert.equal(buy.samples, 2048);
  assert.equal(buy.decision, 'BUY');
  assert.equal(buy.directions.up, buy.samples);
  assert.ok(buy.plan.sl < buy.plan.entry && buy.plan.entry < buy.plan.tp);
  assert.equal(buy.closedAt, now);
  assert.deepEqual(evaluateMarket(trend, now + 500), buy);
  const sell = evaluateMarket(feed(now, () => -1), now);
  assert.equal(sell.decision, 'SELL');
  assert.ok(sell.plan.tp < sell.plan.entry && sell.plan.entry < sell.plan.sl);
});

test('waits for weak agreement, inadequate history, stale data and a wrong symbol', () => {
  const mixed = evaluateMarket(feed(now, i => i < 28 ? -1 : 1), now);
  assert.equal(mixed.reason, 'LOW_AGREEMENT');
  assert.ok(mixed.directions.up / mixed.samples < 0.99);
  assert.equal(mixed.plan, undefined);
  const withGap = feed(now, () => 1);
  withGap.candles.splice(200, 1);
  assert.equal(evaluateMarket(withGap, now).reason, 'INSUFFICIENT_HISTORY');
  assert.equal(evaluateMarket(feed(now - 2 * minute, () => 1), now).reason, 'STALE');
  assert.equal(evaluateMarket({...feed(now, () => 1), instrument: 'EUR_USD'}, now).reason, 'INVALID_DATA');
});

test('market endpoint uses only authenticated candle GET and waits when OANDA is unconfigured', async t => {
  const old = {...process.env};
  t.after(() => { process.env = old; });
  delete process.env.OANDA_API_TOKEN;
  const response = {setHeader() {}, status(code) { this.code = code; return this; }, json(body) { return body; }};
  assert.equal((await handler({method: 'GET'}, response)).reason, 'NOT_CONFIGURED');
  assert.equal((await handler({method: 'POST'}, response)).reason, 'METHOD_NOT_ALLOWED');
  Object.assign(process.env, {OANDA_API_TOKEN: 'fixture', OANDA_ACCOUNT_ID: '101-001-10001-001', OANDA_ENV: 'practice'});
  const end = Math.floor(Date.now() / minute) * minute;
  t.mock.method(globalThis, 'fetch', async (url, init) => {
    assert.equal(url.origin, 'https://api-fxpractice.oanda.com');
    assert.ok(url.pathname.endsWith('/instruments/XAU_USD/candles'));
    assert.equal(url.searchParams.get('price'), 'BA');
    assert.equal(init.headers.Authorization, 'Bearer fixture');
    assert.equal(init.method ?? 'GET', 'GET');
    return Response.json(feed(end, () => 1));
  });
  const snapshot = await handler({method: 'GET'}, response);
  assert.equal(snapshot.decision, 'BUY');
  assert.equal(snapshot.environment, 'practice');
  assert.ok(!JSON.stringify(snapshot).includes('fixture'));
});
