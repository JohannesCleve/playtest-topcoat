// Takes a picture of one page of the reader's site, the way a reader's browser
// shows it: Google Chrome without a window, 800 pixels wide, at twice the
// pixel density, in light mode. It waits until the page holds the text given
// with --wait, so a picture taken after an edit shows the rebuilt page, and
// until the page's web fonts have loaded. Then, in the order given, each --run
// evaluates a piece of JavaScript in the page, such as a click, and each --then
// waits until the page holds a text, such as after a form sends the browser to
// another page. It prints the page's title and text as one JSON line, with the
// value of each --run, for the replay to check.
//
// Chrome is driven through its DevTools protocol, over the WebSocket that Node
// has built in, so nothing needs installing. Chrome is the one at CHROME, or
// the usual place on macOS.
//
// Usage: node shot.mjs URL OUT.png [--wait TEXT] [--height PIXELS] [--run JS | --then TEXT]...
import { spawn } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const [url, out, ...rest] = process.argv.slice(2);
const option = (name) => (rest.includes(name) ? rest[rest.indexOf(name) + 1] : undefined);
const wait = option('--wait');
const height = Number(option('--height') ?? 480);
const width = 800;
const actions = [];
for (let i = 0; i < rest.length; i += 1) {
  if (rest[i] === '--run' || rest[i] === '--then') actions.push([rest[i], rest[(i += 1)]]);
}
const chrome = process.env.CHROME ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const devtools = 9233;

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

async function waitFor(what, check, tries = 300) {
  for (let i = 0; i < tries; i += 1) {
    try {
      if (await check()) return;
    } catch {
      // Not there yet.
    }
    await sleep(100);
  }
  throw new Error(`gave up waiting for ${what}`);
}

/** A connection to one tab in Chrome, with a method per DevTools command. */
async function connect(socketUrl) {
  const socket = new WebSocket(socketUrl);
  await new Promise((done, fail) => {
    socket.onopen = done;
    socket.onerror = fail;
  });
  let next = 0;
  const waiting = new Map();
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    const answer = waiting.get(message.id);
    if (!answer) return;
    waiting.delete(message.id);
    if (message.error) answer.fail(new Error(message.error.message));
    else answer.done(message.result);
  };
  const send = (method, params = {}) =>
    new Promise((done, fail) => {
      next += 1;
      waiting.set(next, { done, fail });
      socket.send(JSON.stringify({ id: next, method, params }));
    });
  const page = async (expression) => {
    const { result } = await send('Runtime.evaluate', { expression, returnByValue: true });
    return result.value;
  };
  return { send, page, close: () => socket.close() };
}

const profile = mkdtempSync(join(tmpdir(), 'playtest-chrome-'));
const browser = spawn(
  chrome,
  ['--headless=new', '--hide-scrollbars', `--remote-debugging-port=${devtools}`, `--user-data-dir=${profile}`, 'about:blank'],
  { stdio: 'ignore' },
);
try {
  let target;
  await waitFor('Chrome', async () => {
    const response = await fetch(`http://127.0.0.1:${devtools}/json/new?about:blank`, { method: 'PUT' });
    target = await response.json();
    return true;
  });
  const tab = await connect(target.webSocketDebuggerUrl);
  await tab.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 2, mobile: false });
  await tab.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }] });
  await tab.send('Page.navigate', { url });
  await waitFor(wait ? `the text ${JSON.stringify(wait)}` : 'the page', async () => {
    if (!(await tab.page(`document.readyState === 'complete'`))) {
      // The dev server may still be rebuilding, so load the page again.
      await tab.send('Page.navigate', { url });
      return false;
    }
    if (wait && !(await tab.page(`document.body.innerText.includes(${JSON.stringify(wait)})`))) {
      await tab.send('Page.reload');
      await sleep(400);
      return false;
    }
    // A web font may still be loading, and the picture must show it.
    return tab.page(`document.fonts.status === 'loaded'`);
  });
  await sleep(300);
  const ran = [];
  for (const [kind, value] of actions) {
    if (kind === '--run') {
      // The page's script may still be starting, so give it a moment first.
      await sleep(500);
      const { result } = await tab.send('Runtime.evaluate', { expression: value, returnByValue: true, awaitPromise: true });
      ran.push(result.value ?? null);
    } else {
      await waitFor(`the text ${JSON.stringify(value)}`, async () =>
        tab.page(`document.readyState === 'complete' && document.body.innerText.includes(${JSON.stringify(value)})`),
      );
    }
  }
  await sleep(300);
  const seen = await tab.page(`({ title: document.title, text: document.body.innerText.trim() })`);
  if (actions.length) seen.ran = ran;
  const { data } = await tab.send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(out, Buffer.from(data, 'base64'));
  console.log(JSON.stringify(seen));
  tab.close();
} finally {
  browser.kill();
  await sleep(300);
  rmSync(profile, { recursive: true, force: true });
}
