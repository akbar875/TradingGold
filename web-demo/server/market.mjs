const MINUTE = 60_000;
const NEWS_WINDOW = 30 * MINUTE;
const CANDLE_MAX_AGE = 3 * MINUTE;
const SNAPSHOT_MAX_AGE = 2 * MINUTE;

export const wait = reason => ({decision: 'WAIT', reason});

function utc(value) {
  if (typeof value !== 'string' || !/^\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d(?:\.\d+)?Z?$/.test(value)) return NaN;
  return Date.parse(value.replace(' ', 'T').replace(/Z?$/, 'Z'));
}

function ema(prices, period) {
  const weight = 2 / (period + 1);
  return prices.reduce((average, price) => average + weight * (price - average), prices[0]);
}

export function readTrend(payload, now) {
  if (payload?.meta?.symbol !== 'XAU/USD' || payload.meta.interval !== '1min' || !Array.isArray(payload.values)) return null;
  const bars = payload.values.map(bar => ({start: utc(bar?.datetime), close: Number(bar?.close)}));
  if (bars.some(bar => !Number.isFinite(bar.start) || !Number.isFinite(bar.close) || bar.close <= 0)) return null;
  const closed = bars.filter(bar => bar.start + MINUTE <= now).sort((a, b) => a.start - b.start).slice(-60);
  if (closed.length < 40 || closed.some((bar, index) => index > 0 && bar.start - closed[index - 1].start !== MINUTE)) return null;
  const last = closed.at(-1);
  const candleClosedAt = last.start + MINUTE;
  if (now - candleClosedAt >= CANDLE_MAX_AGE) return null;
  const prices = closed.map(bar => bar.close);
  const fast = ema(prices, 9);
  const slow = ema(prices, 21);
  const direction = fast > slow && last.close > fast && last.close > prices.at(-6) ? 'UP'
    : fast < slow && last.close < fast && last.close < prices.at(-6) ? 'DOWN' : 'FLAT';
  return {direction, candleClosedAt, close: last.close};
}

export function readCalendar(rows, now) {
  if (!Array.isArray(rows)) return null;
  const events = rows.map(row => ({
    name: row?.Event, at: utc(row?.Date), precision: String(row?.DateSpan),
    country: row?.Country, importance: Number(row?.Importance),
  }));
  if (events.some(event => !event.name || !Number.isFinite(event.at) ||
      event.country !== 'United States' || event.importance !== 3 || !['0', '1'].includes(event.precision))) return null;
  const sameDay = at => new Date(at).toISOString().slice(0, 10) === new Date(now).toISOString().slice(0, 10);
  const blocked = events.find(event => Math.abs(event.at - now) <= NEWS_WINDOW || (event.precision === '1' && sameDay(event.at)));
  const boundaries = events.filter(event => event.at > now).map(event => event.precision === '1'
    ? Math.min(Math.floor(event.at / 86_400_000) * 86_400_000, event.at - NEWS_WINDOW)
    : event.at - NEWS_WINDOW);
  return {blocked: blocked?.name ?? null, expiresAt: Math.min(...boundaries)};
}

export function readHeadlines(rows, now) {
  if (!Array.isArray(rows)) return [];
  const topic = /\b(gold|xau|dollar|usd|fed|fomc|inflation|cpi|pce|payrolls?|treasur(?:y|ies)|rates?|tariffs?|sanctions?|ceasefire|yields?)\b/i;
  const articles = rows.map(row => ({
    id: String(row?.id ?? ''), title: row?.title, description: row?.description, publishedAt: utc(row?.date),
  })).filter(article => article.id && typeof article.title === 'string' &&
    typeof article.description === 'string' && article.description.trim() && topic.test(article.title) &&
    article.publishedAt <= now && now - article.publishedAt < 360 * MINUTE);
  return [...new Map(articles.map(article => [article.id, article])).values()]
    .sort((a, b) => b.publishedAt - a.publishedAt || a.id.localeCompare(b.id)).slice(0, 8)
    .map(article => ({...article, title: article.title.slice(0, 180), description: article.description.slice(0, 600)}));
}

export function validAssessment(value) {
  return value && ['UP', 'DOWN', 'UNCLEAR'].includes(value.bias) &&
    typeof value.summary === 'string' && value.summary.trim().length > 0 && value.summary.length <= 400;
}

export function decide(trend, calendar, assessment, headlines, now) {
  if (!trend || now - trend.candleClosedAt >= CANDLE_MAX_AGE) return wait('PRICE_UNAVAILABLE');
  if (!calendar) return wait('CALENDAR_UNAVAILABLE');
  const context = {trend, refreshedAt: now, expiresAt: Math.min(now + SNAPSHOT_MAX_AGE, trend.candleClosedAt + CANDLE_MAX_AGE)};
  if (calendar.blocked) return {...context, ...wait('HIGH_IMPACT'), event: calendar.blocked};
  context.expiresAt = Math.min(context.expiresAt, calendar.expiresAt);
  if (context.expiresAt <= now) return {...context, ...wait('HIGH_IMPACT')};
  if (!headlines.length || !validAssessment(assessment)) return {...context, ...wait('NEWS_UNAVAILABLE')};

  const news = {bias: assessment.bias, summary: assessment.summary, model: assessment.model, publishedAt: headlines[0].publishedAt};
  context.news = news;
  context.expiresAt = Math.min(context.expiresAt, ...headlines.map(item => item.publishedAt + 360 * MINUTE));
  if (context.expiresAt <= now) return {...context, ...wait('NEWS_UNAVAILABLE')};
  if (trend.direction === 'FLAT' || trend.direction !== news.bias) return {...context, ...wait('NO_ALIGNMENT')};
  return {...context, decision: trend.direction === 'UP' ? 'BUY' : 'SELL', reason: 'ALIGNED'};
}

export function currentSnapshot(value, now) {
  if (!value) return wait('NO_SNAPSHOT');
  if (!Number.isFinite(value.expiresAt) || value.expiresAt <= now) return wait('STALE');
  return value;
}
