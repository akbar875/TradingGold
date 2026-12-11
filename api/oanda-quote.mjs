import {freshQuote} from '../web-demo/paper-market.mjs';

export default async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'GET') {
    res.setHeader('Allow', 'GET');
    return res.status(405).json({status: 'METHOD_NOT_ALLOWED'});
  }
  const {OANDA_API_TOKEN: token, OANDA_ACCOUNT_ID: account, OANDA_ENV: environment = 'practice'} = process.env;
  if (!token || !account) return res.status(200).json({status: 'NOT_CONFIGURED'});
  if (!/^\d+(?:-\d+)*$/.test(account) || account.length > 40 || !['practice', 'live'].includes(environment)) {
    return res.status(503).json({status: 'CONFIG_INVALID'});
  }
  try {
    const host = environment === 'live' ? 'https://api-fxtrade.oanda.com' : 'https://api-fxpractice.oanda.com';
    const url = new URL(`/v3/accounts/${account}/pricing?instruments=XAU_USD`, host);
    const response = await fetch(url, {headers: {Authorization: `Bearer ${token}`}, redirect: 'error', signal: AbortSignal.timeout(5000)});
    if (!response.ok) return res.status(502).json({status: 'OFFLINE'});
    const {prices} = await response.json();
    const price = prices?.find(item => item.instrument === 'XAU_USD');
    if (!price || price.tradeable === false || (price.status && price.status !== 'tradeable')) return res.status(200).json({status: 'CLOSED'});
    const quote = {source: 'oanda', time: Date.parse(price.time), bid: Number(price.bids?.[0]?.price), ask: Number(price.asks?.[0]?.price)};
    if (!freshQuote(quote)) return res.status(200).json({status: 'STALE'});
    res.setHeader('Vercel-CDN-Cache-Control', 'max-age=3');
    return res.status(200).json({status: 'READY', quote, environment});
  } catch {
    return res.status(502).json({status: 'OFFLINE'});
  }
}
