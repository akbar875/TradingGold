import {evaluateMarket, waitForMarket} from '../web-demo/server/tradingview-signal.mjs';

export default async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'GET') {
    res.setHeader('Allow', 'GET');
    return res.status(405).json(waitForMarket('METHOD_NOT_ALLOWED'));
  }
  const {OANDA_API_TOKEN: token, OANDA_ACCOUNT_ID: account, OANDA_ENV: environment = 'practice'} = process.env;
  if (!token || !account) return res.status(200).json(waitForMarket('NOT_CONFIGURED'));
  if (!/^[\d-]{1,40}$/.test(account) || !['practice', 'live'].includes(environment)) {
    return res.status(503).json(waitForMarket('CONFIG_INVALID'));
  }

  try {
    const base = environment === 'live' ? 'https://api-fxtrade.oanda.com' : 'https://api-fxpractice.oanda.com';
    const url = new URL(`/v3/accounts/${account}/instruments/XAU_USD/candles`, base);
    url.search = new URLSearchParams({granularity: 'M1', price: 'BA', count: '241'});
    const response = await fetch(url, {headers: {Authorization: `Bearer ${token}`}, redirect: 'error', signal: AbortSignal.timeout(6500)});
    if (!response.ok) return res.status(502).json(waitForMarket('OFFLINE'));
    const snapshot = evaluateMarket(await response.json(), Date.now());
    if (snapshot.expiresAt) res.setHeader('Vercel-CDN-Cache-Control', 'max-age=10');
    return res.status(200).json({...snapshot, environment});
  } catch {
    return res.status(502).json(waitForMarket('OFFLINE'));
  }
}
