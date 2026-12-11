import assert from 'node:assert/strict';
import {test} from 'node:test';
import handler from '../api/oanda-quote.mjs';
import {freshQuote, manualQuote, paperLevels} from '../web-demo/paper-market.mjs';

test('anchors the manual quote and both plans to the entered chart price', () => {
  const quote = manualQuote(3719.930, 1000);
  assert.deepEqual(quote, {source: 'chart', time: 1000, bid: 3719.770, ask: 3720.090});
  assert.deepEqual(paperLevels(quote, 'BUY', 2), {entry: 3720.090, sl: 3718.090, tp: 3723.090});
  assert.deepEqual(paperLevels(quote, 'SELL', 2), {entry: 3719.770, sl: 3721.770, tp: 3716.770});
  assert.equal(paperLevels(quote, 'SELL', 0.20), null);
  assert.ok(freshQuote(quote, 60999));
  assert.ok(!freshQuote(quote, 61000));
});

test('only reads fresh authenticated XAU/USD quotes and keeps credentials server-side', async t => {
  const original = {...process.env};
  t.after(() => { process.env = original; });
  delete process.env.OANDA_API_TOKEN;
  const res = {setHeader() {}, status() { return this; }, json(body) { return body; }};
  assert.equal((await handler({method: 'GET'}, res)).status, 'NOT_CONFIGURED');
  assert.equal((await handler({method: 'POST'}, res)).status, 'METHOD_NOT_ALLOWED');
  Object.assign(process.env, {OANDA_API_TOKEN: 'fixture', OANDA_ACCOUNT_ID: '101-001-12345-001', OANDA_ENV: 'practice'});
  const now = Date.now();
  let time = now;
  t.mock.method(globalThis, 'fetch', async (url, init) => {
    assert.equal(url.origin, 'https://api-fxpractice.oanda.com');
    assert.ok(url.pathname.endsWith('/pricing'));
    assert.equal(url.searchParams.get('instruments'), 'XAU_USD');
    assert.equal(init.method ?? 'GET', 'GET');
    return Response.json({prices: [{instrument: 'XAU_USD', tradeable: true, time: new Date(time).toISOString(),
      bids: [{price: '3719.770'}], asks: [{price: '3720.090'}]}]});
  });
  assert.deepEqual(await handler({method: 'GET'}, res), {status: 'READY', environment: 'practice',
    quote: {source: 'oanda', bid: 3719.770, ask: 3720.090, time: now}});
  time -= 30000;
  assert.equal((await handler({method: 'GET'}, res)).status, 'STALE');
});
