const HISTORY_MOVES = 240;
const MIN_AVERAGE_R = 0.10;
const MIN_LEAD_R = 0.05;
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
  const buyQuote = latest.c + spread / 2;
  const sellQuote = latest.c - spread / 2;
  const buyEntry = roundPrice(buyQuote);
  const sellEntry = roundPrice(sellQuote);
  const plans = {
    BUY: {entry: buyEntry, sl: roundPrice(buyEntry - risk), tp: roundPrice(buyEntry + reward)},
    SELL: {entry: sellEntry, sl: roundPrice(sellEntry + risk), tp: roundPrice(sellEntry - reward)},
  };
  if (plans.BUY.sl <= 0 || plans.SELL.tp <= 0) return null;

  for (const plan of Object.values(plans)) {
    plan.risk = Math.abs(plan.entry - plan.sl);
    if (plan.risk === 0) return null;
    plan.rr = Math.abs(plan.tp - plan.entry) / plan.risk;
    plan.averageR = 0;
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
    let buyExit;
    let sellExit;
    for (let step = start; step < start + HORIZON; step++) {
      price = Math.max(50, price + moves[step]);
      const bid = price - spread / 2;
      const ask = price + spread / 2;
      if (buyHit === 'neither') {
        buyExit = bid;
        if (bid <= plans.BUY.sl) buyHit = 'sl';
        else if (bid >= plans.BUY.tp) buyHit = 'tp';
      }
      if (sellHit === 'neither') {
        sellExit = ask;
        if (ask >= plans.SELL.sl) sellHit = 'sl';
        else if (ask <= plans.SELL.tp) sellHit = 'tp';
      }
    }
    const difference = roundPrice(price) - roundPrice(latest.c);
    directions[difference > 0 ? 'up' : difference < 0 ? 'down' : 'flat']++;
    plans.BUY.hits[buyHit]++;
    plans.SELL.hits[sellHit]++;
    // Use the first exit quote, or the last quote if neither level was reached.
    plans.BUY.averageR += buyExit - buyQuote;
    plans.SELL.averageR += sellQuote - sellExit;
  }
  for (const plan of Object.values(plans)) plan.averageR /= PATH_COUNT * plan.risk;

  const side = plans.BUY.averageR > plans.SELL.averageR ? 'BUY' : 'SELL';
  const best = plans[side].averageR;
  const other = plans[side === 'BUY' ? 'SELL' : 'BUY'].averageR;
  let decision = 'WAIT';
  let reason = 'LOW_RETURN';
  if (best >= MIN_AVERAGE_R) {
    reason = 'CLOSE_RESULTS';
    if (best - other >= MIN_LEAD_R) {
      decision = side;
      reason = 'CLEAR_LEAD';
    }
  }
  return {timestamp: latest.t, directions, plans, decision, reason};
}
