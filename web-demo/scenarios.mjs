const HISTORY_MOVES = 240;
export const PATH_COUNT = 2048;
export const HORIZON = 15;

const roundPrice = price => Math.round(price * 100) / 100;

export function simulate(candles, spread, random = Math.random) {
  const history = candles.slice(-(HISTORY_MOVES + 1));
  if (history.length <= HORIZON || !Number.isFinite(spread) || spread <= 0) return null;
  if (history.some((bar, i) => !Number.isFinite(bar.c) || bar.c <= 0 ||
      !Number.isFinite(bar.t) || (i > 0 && bar.t - history[i - 1].t !== 60000))) return null;

  const moves = history.slice(1).map((bar, i) => bar.c - history[i].c);
  const latest = history.at(-1);
  const typicalMove = moves.slice(-HORIZON).reduce((sum, move) => sum + Math.abs(move), 0) / HORIZON;
  const risk = Math.max(2 * spread, typicalMove * Math.sqrt(HORIZON));
  const reward = 1.5 * risk;
  const buyEntry = roundPrice(latest.c + spread / 2);
  const sellEntry = roundPrice(latest.c - spread / 2);
  const plans = {
    BUY: {entry: buyEntry, sl: roundPrice(buyEntry - risk), tp: roundPrice(buyEntry + reward)},
    SELL: {entry: sellEntry, sl: roundPrice(sellEntry + risk), tp: roundPrice(sellEntry - reward)},
  };
  if (plans.BUY.sl <= 0 || plans.SELL.tp <= 0) return null;

  for (const plan of Object.values(plans)) {
    plan.rr = Math.abs(plan.tp - plan.entry) / Math.abs(plan.entry - plan.sl);
    plan.hits = {tp: 0, sl: 0, neither: 0};
  }

  const directions = {up: 0, down: 0, flat: 0};
  const startCount = moves.length - HORIZON + 1;
  for (let path = 0; path < PATH_COUNT; path++) {
    // Replay a contiguous window so the original order of its moves is preserved.
    const start = Math.floor(random() * startCount);
    let price = latest.c;
    let buyHit = 'neither';
    let sellHit = 'neither';
    for (let step = start; step < start + HORIZON; step++) {
      price = Math.max(50, price + moves[step]);
      const bid = price - spread / 2;
      const ask = price + spread / 2;
      if (buyHit === 'neither') {
        if (bid <= plans.BUY.sl) buyHit = 'sl';
        else if (bid >= plans.BUY.tp) buyHit = 'tp';
      }
      if (sellHit === 'neither') {
        if (ask >= plans.SELL.sl) sellHit = 'sl';
        else if (ask <= plans.SELL.tp) sellHit = 'tp';
      }
    }
    const difference = roundPrice(price) - roundPrice(latest.c);
    directions[difference > 0 ? 'up' : difference < 0 ? 'down' : 'flat']++;
    plans.BUY.hits[buyHit]++;
    plans.SELL.hits[sellHit]++;
  }
  return {timestamp: latest.t, directions, plans};
}
