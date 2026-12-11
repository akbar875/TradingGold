import {HORIZON, PATH_COUNT, simulate} from '../scenarios.mjs';

const MINUTE = 60_000;
const MIN_BARS = 120;
const MAX_BARS = 241;
const CONSENSUS = 0.99;

export const waitForMarket = reason => ({decision: 'WAIT', reason});

export function evaluateMarket(payload, now) {
  if (payload?.instrument !== 'XAU_USD' || payload.granularity !== 'M1' || !Array.isArray(payload.candles)) {
    return waitForMarket('INVALID_DATA');
  }

  const history = [];
  for (const candle of payload.candles.slice(-MAX_BARS)) {
    if (candle?.complete === false) continue;
    const t = Date.parse(candle?.time);
    const bid = Number(candle?.bid?.c);
    const ask = Number(candle?.ask?.c);
    const previous = history.at(-1);
    if (candle?.complete !== true || !Number.isFinite(t) || t % MINUTE !== 0 || t + MINUTE > now ||
        !Number.isFinite(bid) || !Number.isFinite(ask) || bid <= 0 || ask <= bid || (previous && t <= previous.t)) {
      return waitForMarket('INVALID_DATA');
    }
    if (previous && t - previous.t !== MINUTE) history.length = 0;
    history.push({t, c: (bid + ask) / 2, bid, ask});
  }
  const latest = history.at(-1);
  if (!latest) return waitForMarket('INSUFFICIENT_HISTORY');
  const closedAt = latest.t + MINUTE;
  const expiresAt = closedAt + 2 * MINUTE;
  if (now >= expiresAt) return waitForMarket('STALE');
  if (history.length < MIN_BARS) return waitForMarket('INSUFFICIENT_HISTORY');

  // Keep repeated reads of the same candle reproducible across browsers and invocations.
  let state = Math.floor(latest.t / MINUTE) >>> 0;
  const random = () => {
    state = (Math.imul(1664525, state) + 1013904223) >>> 0;
    return state / 4294967296;
  };
  const spread = latest.ask - latest.bid;
  const result = simulate(history, spread, random);
  if (!result) return waitForMarket('INVALID_DATA');

  const {directions, decision, reason, plans} = result;
  const context = {closedAt, expiresAt, spread, directions, samples: PATH_COUNT, horizon: HORIZON};
  if (decision === 'WAIT') return {...context, ...waitForMarket(reason)};
  const agreement = directions[decision === 'BUY' ? 'up' : 'down'] / PATH_COUNT;
  if (agreement < CONSENSUS) return {...context, ...waitForMarket('LOW_AGREEMENT')};
  return {...context, decision, reason: 'ALIGNED', plan: plans[decision]};
}
