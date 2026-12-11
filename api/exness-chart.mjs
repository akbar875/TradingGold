import {createHash, createPrivateKey, sign} from 'node:crypto';
import {GOLD_SYMBOL, INTERVAL, MAX_BARS, readCandleResponse} from '../web-demo/exness-data.mjs';

export function signedHeaders(path, apiKey, privateKey, timestamp = Date.now()) {
  // The Exness-generated hex format starts with the 32-byte Ed25519 seed.
  const seed = Buffer.from(privateKey.slice(0, 64), 'hex');
  const der = Buffer.concat([Buffer.from('302e020100300506032b657004220420', 'hex'), seed]);
  const key = createPrivateKey({key: der, type: 'pkcs8', format: 'der'});
  const data = Buffer.from(JSON.stringify({
    api_key: apiKey, idempotency_key: '', timestamp, sign_version: 1, method: 'GET', path,
    body_hash: createHash('sha256').digest('base64url'),
  }));
  return {'EXN-API-KEY': apiKey, 'EXN-IDEMPOTENCY-KEY': '', 'EXN-TIMESTAMP': String(timestamp),
    'EXN-SIGN-VERSION': '1', 'EXN-DATA': data.toString('base64url'),
    'EXN-SIGN': sign(null, data, key).toString('base64url'), Accept: 'application/json', 'User-Agent': 'AurumDesk/1.0'};
}

export default async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'GET') {
    res.setHeader('Allow', 'GET');
    return res.status(405).json({status: 'METHOD_NOT_ALLOWED'});
  }
  const {EXNESS_ACCESS_POINT: host, EXNESS_ACCOUNT_ID: account, EXNESS_API_KEY: apiKey,
    EXNESS_PRIVATE_KEY_HEX: privateKey, EXNESS_SYMBOL: symbol} = process.env;
  if (![host, account, apiKey, privateKey, symbol].every(Boolean)) return res.status(200).json({status: 'NOT_CONFIGURED'});
  if (!/^https:\/\/[a-z\d-]+\.(?:exness\.com|exness-api\.com)\/?$/i.test(host) ||
      !/^\d{1,20}$/.test(account) || !/^[a-f\d]{128}$/i.test(privateKey) || !GOLD_SYMBOL.test(symbol) || symbol.length > 11) {
    return res.status(503).json({status: 'CONFIG_INVALID'});
  }
  try {
    const to = Math.floor(Date.now() / INTERVAL) * INTERVAL;
    const from = new Date(to - MAX_BARS * INTERVAL).toISOString();
    const query = new URLSearchParams({instrument: symbol, timeframe: 'S15', price_type: 'both', from, to: new Date(to).toISOString()});
    const path = `/v1/market-data/accounts/${account}/candles?${query}`;
    const response = await fetch(new URL(path, host), {headers: signedHeaders(path, apiKey, privateKey),
      redirect: 'error', signal: AbortSignal.timeout(5000)});
    if (response.status === 429) return res.status(429).json({status: 'RATE_LIMIT'});
    if (!response.ok) return res.status(502).json({status: 'OFFLINE'});
    const snapshot = readCandleResponse(await response.json(), symbol, to);
    if (!snapshot.quote) return res.status(200).json({status: 'NO_CANDLES'});
    res.setHeader('Vercel-CDN-Cache-Control', 'max-age=5');
    return res.status(200).json({status: 'READY', ...snapshot});
  } catch {
    return res.status(502).json({status: 'OFFLINE'});
  }
}
