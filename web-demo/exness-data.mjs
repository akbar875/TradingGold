export const INTERVAL = 15_000;
export const MAX_BARS = 80;
export const GOLD_SYMBOL = /^XAUUSD[A-Za-z0-9._-]{0,14}$/i;

export async function unpackTickArchive(buffer) {
  const zip = new DataView(buffer);
  let end = zip.byteLength - 22;
  const minimum = Math.max(0, end - 65_535);
  while (end >= minimum && zip.getUint32(end, true) !== 0x06054b50) end--;
  if (end < minimum || zip.getUint16(end + 10, true) !== 1) throw new Error('Arsip Exness harus memuat satu CSV.');
  const entry = zip.getUint32(end + 16, true);
  if (zip.getUint32(entry, true) !== 0x02014b50 || zip.getUint16(entry + 10, true) !== 8) throw new Error('Format arsip Exness tidak didukung.');
  const size = zip.getUint32(entry + 20, true);
  const expected = zip.getUint32(entry + 24, true);
  const local = zip.getUint32(entry + 42, true);
  if (zip.getUint32(local, true) !== 0x04034b50 || expected > 40 * 1024 * 1024) throw new Error('Arsip Exness terlalu besar atau rusak.');
  const start = local + 30 + zip.getUint16(local + 26, true) + zip.getUint16(local + 28, true);
  if (start + size > entry) throw new Error('Arsip Exness tidak lengkap.');
  const compressed = new Blob([new Uint8Array(buffer, start, size)]);
  const reader = compressed.stream().pipeThrough(new DecompressionStream('deflate-raw')).getReader();
  const decoder = new TextDecoder();
  let text = '', length = 0;
  try {
    while (true) {
      const {value, done} = await reader.read();
      if (done) break;
      length += value.byteLength;
      if (length > expected) throw new Error('Ukuran arsip Exness tidak valid.');
      text += decoder.decode(value, {stream: true});
    }
  } finally {
    await reader.cancel();
  }
  if (length !== expected) throw new Error('Arsip Exness tidak lengkap.');
  return text + decoder.decode();
}

export function readTickCsv(text, cutoff = Infinity) {
  const rows = text.replace(/^\uFEFF/, '').trim().split(/\r?\n/);
  const fields = row => row.split(',').map(cell => cell.trim().replace(/^"|"$/g, ''));
  const header = fields(rows.shift()).map(cell => cell.toLowerCase());
  const [s, t, b, a] = ['symbol', 'timestamp', 'bid', 'ask'].map(name => header.indexOf(name));
  if ([s, t, b, a].includes(-1)) throw new Error('CSV Exness perlu kolom Symbol, Timestamp, Bid, dan Ask.');
  let symbol, latest, bar;
  const candles = [];
  for (const row of rows) {
    if (!row.trim()) continue;
    const values = fields(row);
    const instrument = values[s];
    if (!GOLD_SYMBOL.test(instrument) || (symbol && symbol !== instrument)) throw new Error('Pilih CSV dengan satu simbol emas Exness.');
    symbol = instrument;
    const stamp = values[t]?.replace(' ', 'T');
    const time = /(?:Z|[+-]\d\d:\d\d)$/.test(stamp) ? Date.parse(stamp) : NaN;
    const bid = Number(values[b]);
    const ask = Number(values[a]);
    if (!Number.isFinite(time) || !(bid > 0) || !Number.isFinite(ask) || ask < bid || time < (latest?.time ?? 0)) {
      throw new Error('Ada tick atau urutan waktu yang tidak valid di CSV.');
    }
    if (time > cutoff) break;
    latest = {time, bid, ask};
    const start = Math.floor(time / INTERVAL) * INTERVAL;
    if (bar?.time !== start) {
      bar = {time: start, open: bid, high: bid, low: bid, close: bid};
      candles.push(bar);
      if (candles.length > MAX_BARS) candles.shift();
    }
    bar.high = Math.max(bar.high, bid);
    bar.low = Math.min(bar.low, bid);
    bar.close = bid;
  }
  if (!latest) throw new Error('Tidak ada tick sebelum waktu yang dipilih.');
  return {symbol, candles, quote: latest};
}

export function readCandleResponse(data, symbol, closedBefore) {
  if (!Array.isArray(data?.candles)) throw new Error('Invalid candles');
  const candles = [];
  let quote;
  for (const candle of data.candles) {
    const time = Date.parse(candle?.time);
    if (!Number.isFinite(time) || time % INTERVAL !== 0 || time <= (candles.at(-1)?.time ?? -1)) throw new Error('Invalid candle time');
    if (time + INTERVAL > closedBefore) break;
    const {open, high, low, close} = candle.bid ?? {};
    const ask = candle.ask?.close;
    if (![open, high, low, close, ask].every(value => Number.isFinite(value) && value > 0) ||
        low > Math.min(open, close) || high < Math.max(open, close) || ask < close) throw new Error('Invalid Bid/Ask');
    candles.push({time, open, high, low, close});
    quote = {time: time + INTERVAL, bid: close, ask};
  }
  return {symbol, candles: candles.slice(-MAX_BARS), quote};
}
