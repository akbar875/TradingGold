import {createHash, timingSafeEqual} from 'node:crypto';
import {wait} from '../web-demo/server/market.mjs';
import {buildSnapshot, redis, SNAPSHOT_KEY} from '../web-demo/server/services.mjs';

const digest = value => createHash('sha256').update(value).digest();

export default async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'GET' && req.method !== 'POST') {
    res.setHeader('Allow', 'GET, POST');
    return res.status(405).json(wait('METHOD_NOT_ALLOWED'));
  }
  const secret = process.env.CRON_SECRET;
  if (!secret || !timingSafeEqual(digest(req.headers.authorization || ''), digest(`Bearer ${secret}`))) {
    return res.status(401).json(wait('UNAUTHORIZED'));
  }
  const provider = process.env.MARKET_AI_PROVIDER || 'openai';
  const apiKey = provider === 'openrouter' ? 'OPENROUTER_API_KEY' : 'OPENAI_API_KEY';
  if (!['openrouter', 'openai'].includes(provider)) return res.status(503).json(wait('NOT_CONFIGURED'));
  if (['UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_REST_TOKEN', 'TWELVE_DATA_API_KEY',
    'TRADING_ECONOMICS_API_KEY', apiKey].some(name => !process.env[name])) {
    return res.status(503).json(wait('NOT_CONFIGURED'));
  }

  try {
    // The lease expires even if an invocation crashes. Upstream timeouts bound a run below the lease.
    if (await redis(['SET', `${SNAPSHOT_KEY}:lease`, '1', 'NX', 'EX', 55]) !== 'OK') {
      return res.status(202).json({status: 'SKIPPED'});
    }
    const snapshot = await buildSnapshot(provider);
    snapshot.expiresAt ??= Date.now() + 120_000;
    await redis(['SET', SNAPSHOT_KEY, JSON.stringify(snapshot), 'EX', 600]);
    return res.status(200).json({status: 'UPDATED', decision: snapshot.decision, reason: snapshot.reason});
  } catch {
    return res.status(503).json(wait('OFFLINE'));
  }
}
