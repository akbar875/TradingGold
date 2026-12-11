import {currentSnapshot, wait} from '../web-demo/server/market.mjs';
import {redis, SNAPSHOT_KEY} from '../web-demo/server/services.mjs';

export default async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'GET') {
    res.setHeader('Allow', 'GET');
    return res.status(405).json(wait('METHOD_NOT_ALLOWED'));
  }
  if (!process.env.UPSTASH_REDIS_REST_URL || !process.env.UPSTASH_REDIS_REST_TOKEN) {
    return res.status(200).json(wait('NOT_CONFIGURED'));
  }
  try {
    const stored = await redis(['GET', SNAPSHOT_KEY]);
    return res.status(200).json(currentSnapshot(JSON.parse(stored), Date.now()));
  } catch {
    return res.status(503).json(wait('OFFLINE'));
  }
}
