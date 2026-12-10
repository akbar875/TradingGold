import assert from 'node:assert/strict';
import {test} from 'node:test';
import {HORIZON, PATH_COUNT, simulate} from '../web-demo/scenarios.mjs';

const SPREAD = 0.32;

function closedCandles(moves) {
  let close = 3200;
  return [{t: 0, c: close}, ...moves.map((move, index) => {
    close += move;
    return {t: (index + 1) * 60000, c: close};
  })];
}

test('samples 2,048 paths and reports direction and first barriers for both sides', () => {
  const candles = closedCandles(Array(HORIZON).fill(1));
  let draws = 0;
  const result = simulate(candles, SPREAD, () => {
    draws++;
    return 0;
  });

  assert.equal(draws, 2048);
  assert.equal(result.timestamp, candles.at(-1).t);
  assert.deepEqual(result.directions, {up: PATH_COUNT, down: 0, flat: 0});
  const {BUY, SELL} = result.plans;
  assert.ok(BUY.sl < candles.at(-1).c - SPREAD / 2 && BUY.entry < BUY.tp);
  assert.ok(SELL.sl > candles.at(-1).c + SPREAD / 2 && SELL.tp < SELL.entry);
  assert.deepEqual(BUY.hits, {tp: PATH_COUNT, sl: 0, neither: 0});
  assert.deepEqual(SELL.hits, {tp: 0, sl: PATH_COUNT, neither: 0});
  assert.equal(result.decision, 'BUY');
  assert.equal(simulate(closedCandles(Array(HORIZON).fill(-1)), SPREAD, () => 0).decision, 'SELL');
});

test('retains a stop reached earlier in a path that ends up', () => {
  const moves = [-10, ...Array(HORIZON - 1).fill(1)];
  const result = simulate(closedCandles(moves), SPREAD, () => 0);
  assert.equal(result.directions.up, PATH_COUNT);
  assert.equal(result.plans.BUY.hits.sl, PATH_COUNT);
  assert.ok(result.plans.BUY.averageR < 0);
});

test('keeps flat paths separate and rejects missing or unordered history', () => {
  const candles = closedCandles(Array(HORIZON).fill(0));
  const result = simulate(candles, SPREAD, () => 0);
  assert.equal(result.directions.flat, PATH_COUNT);
  assert.equal(result.plans.BUY.hits.neither, PATH_COUNT);
  assert.equal(result.plans.SELL.hits.neither, PATH_COUNT);
  assert.equal(result.plans.BUY.averageR.toFixed(2), '-0.50');
  assert.equal(result.decision, 'WAIT');
  assert.equal(result.reason, 'LOW_RETURN');
  assert.equal(simulate(candles.slice(1), SPREAD), null);
  assert.equal(simulate([...candles].reverse(), SPREAD), null);
});

test('waits when both sides have similar positive results', () => {
  const moves = [...Array(HORIZON).fill(1), ...Array(HORIZON).fill(-1)];
  let draws = 0;
  const result = simulate(closedCandles(moves), SPREAD, () => draws++ % 2 === 0 ? 0 : 0.999);
  assert.ok(result.plans.BUY.averageR > 0.10);
  assert.ok(result.plans.SELL.averageR > 0.10);
  assert.equal(result.decision, 'WAIT');
  assert.equal(result.reason, 'CLOSE_RESULTS');
});
