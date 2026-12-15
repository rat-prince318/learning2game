import {createServer} from 'node:http';
import {batchLimit, requestDescriptions, validFigure} from '../pages/course-vision.js';
import {developerLimit, makeRequest, readLessons, verifyLessons} from '../pages/course-import.js';

const origin = 'https://tywh202.github.io';
const model = 'deepseek-flash';
const extensions = new Set(['txt', 'md', 'markdown', 'pdf', 'docx', 'pptx']);
const exactFields = (obj, fields) => obj && typeof obj === 'object' && !Array.isArray(obj)
  && Object.keys(obj).length === fields.length && fields.every(field => Object.hasOwn(obj, field));

// Check the JPEG envelope and frame size before sending any pixels upstream.
// Client-generated JPEGs are baseline or progressive, with no remote references.
function validFrame(image) {
  if (!exactFields(image, ['data', 'context']) || !validFigure(image)) return false;
  const data = Buffer.from(image.data.slice(image.data.indexOf(',') + 1), 'base64');
  if (data.length < 30 || data.readUInt16BE(0) !== 0xffd8 || data.readUInt16BE(data.length - 2) !== 0xffd9) return false;
  let frame = false;
  for (let i = 2; i + 4 < data.length;) {
    if (data[i++] !== 0xff) return false;
    const marker = data[i++];
    const length = data.readUInt16BE(i);
    if (length < 2 || i + length >= data.length - 2) return false;
    if (marker === 0xc0 || marker === 0xc2) {
      if (frame || length < 11) return false;
      const height = data.readUInt16BE(i + 3), width = data.readUInt16BE(i + 5);
      if (!width || !height || height > 1600 || width > 1600) return false;
      frame = true;
    }
    if (marker === 0xda) return frame && length >= 8;
    i += length;
  }
  return false;
}

function inputStatus(data, vision) {
  if (!exactFields(data, ['language', 'files', vision ? 'figures' : 'excerpts']) || !['zh', 'en'].includes(data.language)
      || !Array.isArray(data.files) || data.files.length !== 1) return 400;
  const [file] = data.files;
  if (!exactFields(file, ['size', 'extension']) || !extensions.has(file.extension)
      || !Number.isSafeInteger(file.size) || file.size < 1) return 400;
  if (file.size > developerLimit) return 413;
  if (vision) {
    const {figures} = data;
    if (!['pdf', 'pptx', 'docx'].includes(file.extension) || !Array.isArray(figures)
        || !figures.length || figures.length > batchLimit || !figures.every(validFrame)) return 400;
    return 200;
  }
  const {excerpts} = data;
  if (!Array.isArray(excerpts) || !excerpts.length || excerpts.length > 36
      || !excerpts.every(s => typeof s === 'string' && s.length <= 480 && s.trim())) return 400;
  return 200;
}

// Limit work even for clients that forge the original file metadata.
export function courseServer({key = process.env.DEEPSEEK_API_KEY, send = fetch, now = Date.now} = {}) {
  let inFlight = 0;
  const recent = [];
  return createServer(async (req, res) => {
    const reply = (status, body = {}) => {
      res.writeHead(status, {'Cache-Control': 'no-store', 'Content-Type': 'application/json; charset=utf-8',
        'X-Content-Type-Options': 'nosniff'});
      res.end(status === 204 ? '' : JSON.stringify(body));
    };
    if (req.url === '/health' && req.method === 'GET') return reply(key ? 200 : 503, {model, ready: Boolean(key)});
    const vision = req.url === '/v1/vision';
    if (!vision && req.url !== '/v1/lessons') return reply(404);
    const limit = vision ? 1_470_000 : 112_000;
    res.setHeader('Vary', 'Origin');
    if (req.headers.origin !== origin) return reply(403);
    res.setHeader('Access-Control-Allow-Origin', origin);
    if (req.method === 'OPTIONS') {
      res.setHeader('Access-Control-Allow-Headers', 'Content-Type');
      res.setHeader('Access-Control-Allow-Methods', 'POST');
      res.setHeader('Access-Control-Max-Age', '600');
      return reply(204);
    }
    if (req.method !== 'POST') return reply(405);
    if (!/^application\/json(?:;|$)/i.test(req.headers['content-type'] || '')) return reply(415);
    if (Number(req.headers['content-length']) > limit) return reply(413);
    let data;
    try {
      const chunks = [];
      let length = 0;
      for await (const chunk of req) {
        length += chunk.length;
        if (length > limit) return reply(413);
        chunks.push(chunk);
      }
      data = JSON.parse(Buffer.concat(chunks).toString('utf8'));
    } catch { return reply(400); }
    const status = inputStatus(data, vision);
    if (status !== 200) return reply(status);
    if (!key) return reply(503);

    // A rolling per-instance limit. No IP, course content or key in logs.
    const time = now();
    while (recent.length && recent[0] <= time - 600_000) recent.shift();
    if (inFlight >= 3 || recent.length >= 20) return reply(429);
    recent.push(time);
    inFlight++;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 100_000);
    res.on('close', () => controller.abort());
    try {
      const settings = {base: 'https://api.deepseek.com', protocol: 'openai', key, model};
      if (vision) {
        const descriptions = await requestDescriptions(data.figures, settings, data.language, controller.signal, send);
        return reply(200, {model, descriptions});
      }
      const excerpts = data.excerpts.map((text, ref) => ({text, ref}));
      const {endpoint, headers, request} = makeRequest(settings, data.language, excerpts, '4');
      request.max_tokens = 6000;
      request.temperature = 0.25;
      const response = await send(endpoint, {method: 'POST', headers, redirect: 'error',
        signal: controller.signal, body: JSON.stringify(request)});
      if (!response.ok) return reply(response.status === 429 ? 429 : 502);
      try {
        const raw = await readLessons(response, data.language === 'en');
        const lessons = verifyLessons(raw, excerpts, data.language === 'en')
          .map(({source_ref, ...item}) => ({...item, source: source_ref}));
        return reply(200, {model, lessons});
      } catch { return reply(422); }
    } catch (error) {
      if (controller.signal.aborted) return reply(504);
      if (vision && error.code === 'rate') return reply(429);
      if (vision && error.code === 'unsupported') return reply(415);
      if (vision && error.code === 'bad_response') return reply(422);
      if (vision && error.code === 'timeout') return reply(504);
      return reply(502);
    } finally {
      inFlight--;
      clearTimeout(timer);
    }
  });
}
