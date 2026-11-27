// Minimal Chrome DevTools Protocol client for MY isolated Cursor instance (launched with
// --remote-debugging-port on 127.0.0.1). Input goes to that renderer only: no OS-level keystrokes,
// so nothing can reach another app, and the window need not be frontmost.
//   node cdp.mjs <port> <titleSubstring> eval '<js>'
//   node cdp.mjs <port> <titleSubstring> type '<text>'
//   node cdp.mjs <port> <titleSubstring> key <key> [meta|ctrl|shift|alt ...]
//   node cdp.mjs <port> <titleSubstring> targets
const [port, want, cmd, ...args] = process.argv.slice(2);
const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
if (cmd === "targets") { console.log(JSON.stringify(list.map(t => [t.type, t.title, t.url.slice(0, 80)]))); process.exit(0); }
const t = list.find(x => x.type === "page" && x.title.includes(want));
if (!t) { console.error("no target", JSON.stringify(list.map(x => x.title))); process.exit(2); }
const ws = new WebSocket(t.webSocketDebuggerUrl);
let id = 0; const pending = new Map();
ws.onmessage = (m) => { const d = JSON.parse(m.data); if (pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); } };
await new Promise(r => ws.onopen = r);
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const MOD = { alt: 1, ctrl: 2, meta: 4, shift: 8 };
const CODES = { s: ["KeyS", 83], d: ["KeyD", 68], End: ["End", 35], Home: ["Home", 36], Enter: ["Enter", 13],
  ArrowDown: ["ArrowDown", 40], ArrowUp: ["ArrowUp", 38], Escape: ["Escape", 27], z: ["KeyZ", 90], p: ["KeyP", 80] };
let out;
if (cmd === "eval") {
  out = await send("Runtime.evaluate", { expression: args[0], returnByValue: true, awaitPromise: true });
  out = out.result?.result?.value ?? out.result;
} else if (cmd === "type") {
  out = await send("Input.insertText", { text: args[0] });
} else if (cmd === "key") {
  const key = args[0]; const mods = args.slice(1).reduce((a, m) => a | (MOD[m] || 0), 0);
  const [code, kc] = CODES[key] || [key, 0];
  const base = { key, code, windowsVirtualKeyCode: kc, nativeVirtualKeyCode: kc, modifiers: mods };
  await send("Input.dispatchKeyEvent", { type: "rawKeyDown", ...base });
  out = await send("Input.dispatchKeyEvent", { type: "keyUp", ...base });
}
console.log(JSON.stringify(out ?? null));
ws.close();
process.exit(0);
