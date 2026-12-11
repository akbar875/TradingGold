export const OANDA_MAX_AGE = 20_000;
export const MANUAL_MAX_AGE = 60_000;

export function freshQuote(quote, now = Date.now()) {
  const maxAge = quote?.source === 'chart' ? MANUAL_MAX_AGE : OANDA_MAX_AGE;
  return quote && Number.isFinite(quote.bid) && Number.isFinite(quote.ask) &&
    quote.bid > 0 && quote.ask >= quote.bid && Number.isFinite(quote.time) &&
    quote.time <= now + 2000 && now - quote.time < maxAge;
}

const round = price => Math.round(price * 1000) / 1000;

export function manualQuote(midpoint, time = Date.now()) {
  if (!Number.isFinite(midpoint) || midpoint <= 0.16) return null;
  return {bid: round(midpoint - 0.16), ask: round(midpoint + 0.16), time, source: 'chart'};
}

export function paperLevels(quote, side, distance) {
  if (!quote || !Number.isFinite(distance) || distance <= quote.ask - quote.bid) return null;
  const direction = side === 'BUY' ? 1 : -1;
  const entry = side === 'BUY' ? quote.ask : quote.bid;
  const sl = round(entry - direction * distance);
  const tp = round(entry + direction * distance * 1.5);
  if (sl <= 0 || tp <= 0 || (side === 'BUY' ? sl >= quote.bid : sl <= quote.ask)) return null;
  return {entry, sl, tp};
}
