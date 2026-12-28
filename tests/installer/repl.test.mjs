import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import test from "node:test";

import { CODE_PATHS } from "../../docs/public/installer/const.js";
import {
  Repl,
  eraseFiles,
  findInstalled,
  pushBundle,
  splitB64,
  stopWatchdog,
} from "../../docs/public/installer/repl.js";

function randomBytes(n) {
  const out = new Uint8Array(n);
  for (let i = 0; i < n; i += 1) out[i] = (i * 7 + 3) % 256;
  return out;
}

function toB64(bytes) {
  let binary = "";
  bytes.forEach((b) => {
    binary += String.fromCharCode(b);
  });
  return Buffer.from(binary, "binary").toString("base64");
}

test("every chunk is independently valid base64 (length is a multiple of 4)", () => {
  for (const size of [1, 2, 3, 100, 1023, 1024, 1025, 3000]) {
    const b64 = toB64(randomBytes(size));
    for (const chunk of splitB64(b64, 1024)) {
      assert.equal(chunk.length % 4, 0, `chunk length ${chunk.length} for input size ${size}`);
    }
  }
});

test("concatenated chunks decode back to the original bytes", () => {
  for (const size of [1, 2, 3, 100, 1023, 1024, 1025, 3000]) {
    const original = randomBytes(size);
    const b64 = toB64(original);
    const rebuilt = splitB64(b64, 1024).join("");
    const decoded = Buffer.from(rebuilt, "base64");
    assert.deepEqual(new Uint8Array(decoded), original);
  }
});

const RAW_BANNER = "raw REPL; CTRL-B to exit\r\n>";

// Just enough of MicroPython's raw REPL to follow enterRaw(): a running
// program keeps its modules in RAM after Ctrl-C and only loses them on a soft
// reboot (Ctrl-D on an empty line).
class FakeBoard {
  constructor() {
    this.modulesInRam = ["application", "microdot"];
    this.raw = false;
    this.pending = [];
    this.waiting = null;
    this.readable = { getReader: () => ({ read: () => this._read(), cancel: async () => {} }) };
    this.writable = {
      getWriter: () => ({ write: async (bytes) => this._receive(bytes), releaseLock: () => {} }),
    };
  }

  async open() {}
  async close() {}

  _send(text) {
    this.pending.push(new TextEncoder().encode(text));
    this._flush();
  }

  _read() {
    return new Promise((resolve) => {
      this.waiting = resolve;
      this._flush();
    });
  }

  _flush() {
    if (!this.waiting || !this.pending.length) return;
    const resolve = this.waiting;
    this.waiting = null;
    resolve({ value: this.pending.shift(), done: false });
  }

  _receive(bytes) {
    for (const byte of bytes) {
      if (byte === 0x01) {
        this.raw = true;
        this._send(RAW_BANNER);
      } else if (byte === 0x04 && this.raw) {
        this.modulesInRam = [];
        this._send(`OK\r\nMPY: soft reboot\r\n${RAW_BANNER}`);
      }
    }
  }
}

test("enterRaw frees the RAM held by an already installed controller", async () => {
  const board = new FakeBoard();
  const repl = new Repl(board);
  await repl.open();

  await repl.enterRaw();

  assert.deepEqual(board.modulesInRam, []);
  assert.equal(repl.buffer, "");
});

// Runs the generated code against an in-memory `os`, never the real one - it
// deletes everything under "/".
const ERASE_HARNESS = `
import json, sys, types

tree = json.loads(sys.argv[2])

def node(path):
    found = tree
    for part in [p for p in path.split("/") if p]:
        found = found[part]
    return found

def ilistdir(path):
    for name, child in node(path).items():
        yield (name, 0x4000 if isinstance(child, dict) else 0x8000, 0)

def remove(path):
    parent, name = path.rsplit("/", 1)
    assert not isinstance(node(path), dict), path
    del node(parent)[name]

def rmdir(path):
    parent, name = path.rsplit("/", 1)
    assert node(path) == {}, path
    del node(parent)[name]

fake_os = types.ModuleType("os")
fake_os.ilistdir, fake_os.remove, fake_os.rmdir = ilistdir, remove, rmdir
sys.modules["os"] = fake_os
exec(sys.argv[1], {})
print(json.dumps(tree))
`;

const BOARD_TREE = {
  "main.py": 1,
  "config.json": 1,
  "config.dev.json": 1,
  "notes.txt": 1,
  certs: { "old.der": 1, src: { "main.py": 1 } },
  src: { "state.py": 1, webui: { static: { "index.html": 1 } }, empty: {} },
  lib: { "mqtt_as.py": 1 },
};

function eraseBoard(tree) {
  const board = {
    left: tree,
    exec: async (code) => {
      const output = execFileSync("python", ["-c", ERASE_HARNESS, code, JSON.stringify(tree)]).toString();
      const [count, rest] = output.trim().split(/\r?\n/);
      board.left = JSON.parse(rest);
      return `${count}\r\n`;
    },
  };
  return board;
}

test("eraseFiles removes every file and directory and reports the file count", async () => {
  const board = eraseBoard(BOARD_TREE);

  assert.equal(await eraseFiles(board), 9);
  assert.deepEqual(board.left, {});
});

test("eraseFiles limited to the code paths keeps settings, certificates and other files", async () => {
  const board = eraseBoard(BOARD_TREE);

  assert.equal(await eraseFiles(board, CODE_PATHS), 4);
  assert.deepEqual(board.left, {
    "config.json": 1,
    "config.dev.json": 1,
    "notes.txt": 1,
    certs: { "old.der": 1, src: { "main.py": 1 } },
  });
});

test("eraseFiles limited to the code paths copes with an interrupted update", async () => {
  const board = eraseBoard({ "config.json": 1, src: {} });

  assert.equal(await eraseFiles(board, CODE_PATHS), 0);
  assert.deepEqual(board.left, { "config.json": 1 });
});

// Runs the generated code for real, in a directory standing in for the board.
async function findOn(files) {
  const dir = mkdtempSync(join(tmpdir(), "pspixel-"));
  try {
    for (const [path, content] of Object.entries(files)) {
      mkdirSync(dirname(join(dir, path)), { recursive: true });
      writeFileSync(join(dir, path), typeof content === "string" ? content : JSON.stringify(content));
    }
    let output;
    const repl = {
      exec: async (code) => {
        output = execFileSync("python", ["-X", "utf8", "-c", code], { cwd: dir }).toString();
        return output;
      },
    };
    return { found: await findInstalled(repl), output };
  } finally {
    rmSync(dir, { recursive: true });
  }
}

const SAVED = {
  app: { type: "pspixel", version: "1.2.0" },
  device: { name: "Salon żółty" },
  leds: { count: 60 },
  network: { wifi: { ssid: "Home", password: "wifi-secret" } },
  mqtt: { password: "mqtt-secret" },
};
const { app: _app, ...SAVED_BEFORE_APP_ENTRY } = SAVED;

test("findInstalled recognises PSPixel by the app entry", async () => {
  const { found } = await findOn({ "config.json": SAVED });
  assert.deepEqual(found, { name: "Salon żółty", version: "1.2.0" });
});

test("findInstalled recognises a version from before the app entry existed", async () => {
  const { found } = await findOn({
    "config.json": SAVED_BEFORE_APP_ENTRY,
    "src/state.py": 'import asyncio\n\nVERSION = "1.1.0"\n',
  });
  assert.deepEqual(found, { name: "Salon żółty", version: "1.1.0" });
});

test("findInstalled trusts the installed code over the saved version", async () => {
  const { found } = await findOn({ "config.json": SAVED, "src/state.py": 'VERSION = "1.1.0"\n' });
  assert.equal(found.version, "1.1.0");
});

const CODE = { "src/state.py": 'VERSION = "1.1.0"\n' };

test("findInstalled does not need a device name", async () => {
  const { device: _device, ...unnamed } = SAVED;
  const { found } = await findOn({ "config.json": unnamed });
  assert.deepEqual(found, { name: "", version: "1.2.0" });
});

test("findInstalled accepts a partial config next to PSPixel's code", async () => {
  const configs = [
    { network: SAVED.network },
    { leds: SAVED.leds },
    { app: {}, leds: SAVED.leds },
    { app: null, device: null, mqtt: SAVED.mqtt },
  ];
  for (const config of configs) {
    const { found } = await findOn({ ...CODE, "config.json": config });
    assert.deepEqual(found, { name: "", version: "1.1.0" }, JSON.stringify(config));
  }
});

test("findInstalled skips boards whose settings an update would not carry over", async () => {
  const boards = [
    { ...CODE, "config.json": { device: SAVED.device, leds: SAVED.leds, wifi: { ssid: "Home" } } },
    { ...CODE, "config.json": { ...SAVED, app: { type: "other" } } },
    { ...CODE, "config.json": "{ broken" },
    CODE,
  ];
  for (const files of boards) {
    assert.equal((await findOn(files)).found, null);
  }
});

test("findInstalled reads the config the controller itself would use", async () => {
  const { found } = await findOn({
    "config.json": SAVED,
    "config.dev.json": { ...SAVED, device: { name: "Dev" } },
  });
  assert.equal(found.name, "Dev");
});

test("findInstalled never sends passwords to the browser", async () => {
  const { output } = await findOn({ "config.json": SAVED });
  assert.doesNotMatch(output, /secret/);
});

test("findInstalled returns null when there is no usable PSPixel config", async () => {
  const boards = [
    {},
    { "main.py": "print(1)" },
    { "config.json": "{ broken" },
    { "config.json": "[1, 2]" },
    { "config.json": { wifi: { ssid: "Home" }, leds: { count: 60 } } },
    { "config.json": { ...SAVED, app: { type: "other" } } },
    { "config.json": { ...SAVED, device: 5 } },
  ];
  for (const files of await Promise.all(boards.map(findOn))) {
    assert.equal(files.found, null);
  }
});

const WATCHDOG_HARNESS = `
import json, sys, types

machine, fake_os = types.ModuleType("machine"), types.ModuleType("os")
machine.mem32 = {}
fake_os.uname = lambda: types.SimpleNamespace(machine=sys.argv[2])
sys.modules["machine"], sys.modules["os"] = machine, fake_os
exec(sys.argv[1], {})
print(json.dumps(machine.mem32))
`;

async function memoryWrites(boardName) {
  let writes;
  await stopWatchdog({
    exec: async (code) => {
      writes = JSON.parse(execFileSync("python", ["-c", WATCHDOG_HARNESS, code, boardName]).toString());
      return "";
    },
  });
  return writes;
}

test("stopWatchdog clears the RP2040 watchdog's enable bit", async () => {
  assert.deepEqual(await memoryWrites("Raspberry Pi Pico W with RP2040"), {
    [0x40058000 + 0x3000]: 2 ** 30,
  });
});

test("stopWatchdog leaves other chips alone, the address means something else there", async () => {
  assert.deepEqual(await memoryWrites("Raspberry Pi Pico 2 W with RP2350"), {});
});

test("pushBundle without a form copies the code and leaves config.json alone", async () => {
  const written = [];
  const repl = {
    exec: async (code) => {
      const match = code.match(/^_f=open\("(.+)",'wb'\)$/);
      if (match) written.push(match[1]);
      return "";
    },
  };
  const bundle = { dirs: ["src"], files: [{ path: "main.py", b64: "" }, { path: "src/state.py", b64: "" }] };

  await pushBundle(repl, bundle, null, { verify: false });

  assert.deepEqual(written, ["main.py", "src/state.py"]);
});
