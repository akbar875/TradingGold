import {randomUUID} from 'node:crypto';
import {setTimeout as delay} from 'node:timers/promises';
import {pathToFileURL} from 'node:url';
import {buildSnapshot, redis, SNAPSHOT_KEY} from './services.mjs';

const MINUTE = 60_000;
const LEASE_KEY = `${SNAPSHOT_KEY}:lease`;
const PUBLISH = `
  if redis.call('GET', KEYS[1]) ~= ARGV[1] then return 0 end
  redis.call('SET', KEYS[2], ARGV[2], 'EX', 600)
  redis.call('DEL', KEYS[1])
  return 1
`;

export async function refreshLocalMarket() {
  const token = randomUUID();
  // The lease covers a 75-second model timeout plus the bounded feed and Redis requests.
  if (await redis(['SET', LEASE_KEY, token, 'NX', 'EX', 120]) !== 'OK') return {status: 'SKIPPED'};
  const snapshot = await buildSnapshot('ollama');
  snapshot.expiresAt ??= Date.now() + 2 * MINUTE;
  const published = await redis(['EVAL', PUBLISH, 2, LEASE_KEY, SNAPSHOT_KEY, token, JSON.stringify(snapshot)]);
  return published === 1
    ? {status: 'UPDATED', decision: snapshot.decision, reason: snapshot.reason}
    : {status: 'SKIPPED'};
}

async function run() {
  const required = ['TWELVE_DATA_API_KEY', 'TRADING_ECONOMICS_API_KEY', 'UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_REST_TOKEN'];
  const missing = required.filter(name => !process.env[name]);
  if (missing.length) {
    console.error(`Market worker requires: ${missing.join(', ')}`);
    process.exitCode = 1;
    return;
  }

  const shutdown = new AbortController();
  for (const signal of ['SIGTERM', 'SIGINT']) process.once(signal, () => shutdown.abort());
  console.log('Market worker started (Ollama).');
  while (!shutdown.signal.aborted) {
    const start = Date.now();
    try {
      const result = await refreshLocalMarket();
      console.log(new Date().toISOString(), JSON.stringify(result));
    } catch {
      // Keep cycling after transient failures without logging credentials or provider responses.
      console.error(new Date().toISOString(), 'Market refresh failed. Retrying next cycle.');
    }
    try {
      await delay(Math.max(1000, MINUTE - (Date.now() - start)), undefined, {signal: shutdown.signal});
    } catch (error) {
      if (error.name !== 'AbortError') throw error;
    }
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) await run();
