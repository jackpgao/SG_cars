const targets = await fetch("http://127.0.0.1:9223/json").then((response) => response.json());
const target = targets.find((item) => item.type === "page" && item.url.includes("127.0.0.1:8765")) || targets.find((item) => item.type === "page");

if (!target) {
  throw new Error("No Chrome page target found on port 9223.");
}

const ws = new WebSocket(target.webSocketDebuggerUrl);
let nextId = 1;
const pending = new Map();

ws.onmessage = (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    pending.get(message.id)(message);
    pending.delete(message.id);
  }
};

await new Promise((resolve) => {
  ws.onopen = resolve;
});

function send(method, params = {}) {
  return new Promise((resolve) => {
    const id = nextId++;
    pending.set(id, resolve);
    ws.send(JSON.stringify({ id, method, params }));
  });
}

async function evaluate(expression) {
  const response = await send("Runtime.evaluate", {
    expression,
    awaitPromise: true,
    returnByValue: true,
  });
  return response.result.result.value;
}

await send("Page.enable");
await send("Runtime.enable");
await send("Page.bringToFront");
await send("Emulation.setDeviceMetricsOverride", {
  width: 1440,
  height: 1100,
  deviceScaleFactor: 1,
  mobile: false,
});
await send("Page.navigate", { url: `http://127.0.0.1:8765?fullscreen=${Date.now()}` });

for (let i = 0; i < 40; i += 1) {
  if (await evaluate("Boolean(document.querySelector('#spaceFullscreen') && document.querySelector('#spaceChart canvas'))")) {
    break;
  }
  await new Promise((resolve) => setTimeout(resolve, 250));
}

const rect = await evaluate(`(() => {
  const rect = document.querySelector('#spaceFullscreen').getBoundingClientRect();
  return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
})()`);

await send("Input.dispatchMouseEvent", { type: "mouseMoved", x: rect.x, y: rect.y });
await send("Input.dispatchMouseEvent", { type: "mousePressed", x: rect.x, y: rect.y, button: "left", clickCount: 1 });
await send("Input.dispatchMouseEvent", { type: "mouseReleased", x: rect.x, y: rect.y, button: "left", clickCount: 1 });
await new Promise((resolve) => setTimeout(resolve, 900));

const result = await evaluate(`(() => ({
  fullscreen: document.fullscreenElement === document.querySelector('.space-stage'),
  buttonText: document.querySelector('#spaceFullscreen').textContent,
  chartSize: {
    width: document.querySelector('#spaceChart').clientWidth,
    height: document.querySelector('#spaceChart').clientHeight
  },
  viewport: { width: innerWidth, height: innerHeight }
}))()`);

await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27, nativeVirtualKeyCode: 27 });
await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27, nativeVirtualKeyCode: 27 });
ws.close();

console.log(JSON.stringify(result, null, 2));

if (!result.fullscreen) process.exit(1);
if (result.chartSize.height < 900) process.exit(1);
