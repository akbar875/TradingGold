import {createPrivateKey, createPublicKey, verify} from 'node:crypto';
import assert from 'node:assert/strict';
import {test} from 'node:test';
import handler, {signedHeaders} from '../api/exness-chart.mjs';
import {readCandleResponse, readTickCsv} from '../web-demo/exness-data.mjs';

const start = Date.parse('2026-12-10T12:59:00Z');

test('aggregates ordered Bid ticks with 15-second boundaries, preserving the latest Ask', () => {
  const csv = '"Exness","Symbol","Timestamp","Bid","Ask"\n' +
    '"exness","XAUUSDm","2026-12-10 12:59:00.123Z",3780.000,3780.200\n' +
    '"exness","XAUUSDm","2026-12-10 12:59:14.999Z",3776.672,3776.872\n' +
    '"exness","XAUUSDm","2026-12-10 12:59:15.000Z",3777.100,3777.300\n';
  const cutoff = readTickCsv(csv, start + 14999);
  assert.deepEqual(cutoff.quote, {time: start + 14999, bid: 3776.672, ask: 3776.872});
  assert.deepEqual(cutoff.candles, [{time: start, open: 3780, high: 3780, low: 3776.672, close: 3776.672}]);
  assert.equal(readTickCsv(csv).candles[1].time, start + 15000);
  assert.throws(() => readTickCsv(csv.replace('3776.872', '3776.000')), /tidak valid/);
  assert.throws(() => readTickCsv(csv.replace('12:59:14.999', '12:58:14.999')), /urutan/);
});

test('uses bid and ask from the same closed Exness candle', () => {
  const bar = time => ({time: new Date(time).toISOString(), bid: {open: 3780, high: 3781, low: 3776, close: 3777}, ask: {close: 3777.2}});
  const result = readCandleResponse({candles: [bar(start), bar(start + 15000)]}, 'XAUUSDm', start + 15000);
  assert.equal(result.candles.length, 1);
  assert.deepEqual(result.quote, {time: start + 15000, bid: 3777, ask: 3777.2});
});

test('signs the exact GET path and requires configuration for account-scoped reads', async t => {
  const previous = process.env.EXNESS_API_KEY;
  delete process.env.EXNESS_API_KEY;
  t.after(() => { if (previous !== undefined) process.env.EXNESS_API_KEY = previous; });
  const path = '/v1/market-data/accounts/123/candles?instrument=XAUUSDm&timeframe=S15';
  const seed = '12'.repeat(32);
  const headers = signedHeaders(path, 'fixture', seed + '00'.repeat(32), start);
  const payload = Buffer.from(headers['EXN-DATA'], 'base64url');
  assert.equal(JSON.parse(payload).path, path);
  assert.equal(JSON.parse(payload).method, 'GET');
  assert.equal(headers['EXN-IDEMPOTENCY-KEY'], '');
  const privateKey = createPrivateKey({key: Buffer.from(`302e020100300506032b657004220420${seed}`, 'hex'), type: 'pkcs8', format: 'der'});
  assert.ok(verify(null, payload, createPublicKey(privateKey), Buffer.from(headers['EXN-SIGN'], 'base64url')));
  const response = {setHeader() {}, status(code) { this.code = code; return this; }, json(body) { return body; }};
  assert.deepEqual(await handler({method: 'POST'}, response), {status: 'METHOD_NOT_ALLOWED'});
  assert.deepEqual(await handler({method: 'GET'}, response), {status: 'NOT_CONFIGURED'});
});
