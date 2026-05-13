import { writeFileSync } from "node:fs";

const chromeJson = "http://127.0.0.1:9223/json";
const appUrl = "http://127.0.0.1:8765";

const targets = await fetch(chromeJson).then((response) => response.json());
const target = targets.find((item) => item.type === "page" && item.url.includes("127.0.0.1:8765")) || targets.find((item) => item.type === "page");

if (!target) {
  throw new Error("No Chrome page target found on port 9223.");
}

const ws = new WebSocket(target.webSocketDebuggerUrl);
let nextId = 1;
const pending = new Map();
const errors = [];

ws.onmessage = (event) => {
  const message = JSON.parse(event.data);
  if (message.method === "Runtime.exceptionThrown") {
    errors.push(message.params.exceptionDetails.text || "Runtime exception");
  }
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

async function waitForReady() {
  for (let i = 0; i < 40; i += 1) {
    const result = await send("Runtime.evaluate", {
      expression: "Boolean(window.echarts && document.querySelector('#spaceChart canvas') && document.querySelector('#rowCount')?.innerText !== '0 台')",
      returnByValue: true,
    });
    if (result.result.result.value) return;
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error("Timed out waiting for the 3D chart.");
}

async function runViewport(label, width, height, mobile = false) {
  await send("Emulation.setDeviceMetricsOverride", {
    width,
    height,
    deviceScaleFactor: 1,
    mobile,
  });
  await send("Page.navigate", { url: `${appUrl}?verify3d=${Date.now()}-${label}` });
  await waitForReady();

  const metrics = await send("Runtime.evaluate", {
    awaitPromise: true,
    returnByValue: true,
    expression: `(() => {
      const chartEl = document.querySelector('#spaceChart');
      const canvas = document.querySelector('#spaceChart canvas');
      const chart = echarts.getInstanceByDom(chartEl);
      const option = chart.getOption();
      const totalPoints = option.series.reduce((sum, series) => sum + (series.data ? series.data.length : 0), 0);
      const gl = canvas.getContext('webgl') || canvas.getContext('experimental-webgl') || canvas.getContext('webgl2');
      let pixelSample = null;
      if (gl) {
        const width = gl.drawingBufferWidth;
        const height = gl.drawingBufferHeight;
        const pixels = new Uint8Array(width * height * 4);
        gl.readPixels(0, 0, width, height, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
        let nonTransparent = 0;
        let colorVariance = 0;
        for (let i = 0; i < pixels.length; i += 4) {
          if (pixels[i + 3] > 0) nonTransparent += 1;
          if (Math.abs(pixels[i] - 247) + Math.abs(pixels[i + 1] - 249) + Math.abs(pixels[i + 2] - 251) > 24) {
            colorVariance += 1;
          }
        }
        pixelSample = { width, height, nonTransparent, colorVariance };
      }
      document.querySelector('tbody tr')?.click();
      return {
        canvasCount: document.querySelectorAll('#spaceChart canvas').length,
        chartSize: { width: chartEl.clientWidth, height: chartEl.clientHeight },
        rowCount: document.querySelector('#rowCount')?.innerText,
        spaceNote: document.querySelector('#spaceNote')?.innerText,
        selectedText: document.querySelector('#selectedCar')?.innerText,
        seriesTypes: option.series.map((series) => series.type),
        totalPoints,
        pixelSample,
      };
    })()`,
  });

  const screenshot = await send("Page.captureScreenshot", {
    format: "png",
    captureBeyondViewport: false,
  });
  writeFileSync(`data/verify-3d-${label}.png`, Buffer.from(screenshot.result.data, "base64"));
  return metrics.result.result.value;
}

await send("Page.enable");
await send("Runtime.enable");
await send("Log.enable");
await send("Page.bringToFront");

const desktop = await runViewport("desktop", 1440, 1100, false);
const mobile = await runViewport("mobile", 390, 900, true);

ws.close();

const report = { desktop, mobile, errors };
console.log(JSON.stringify(report, null, 2));

if (errors.length) process.exit(1);
for (const item of [desktop, mobile]) {
  if (!item.seriesTypes.includes("scatter3D")) process.exit(1);
  if (!item.totalPoints) process.exit(1);
  if (!item.pixelSample || item.pixelSample.colorVariance < 1000) process.exit(1);
}
