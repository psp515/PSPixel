import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import test from "node:test";

import { Repl, eraseFiles, splitB64 } from "../../docs/public/installer/repl.js";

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

test("eraseFiles removes every file and directory and reports the file count", async () => {
  const tree = {
    "main.py": 1,
    "config.json": 1,
    "config.dev.json": 1,
    certs: { "old.der": 1 },
    src: { "state.py": 1, webui: { static: { "index.html": 1 } }, empty: {} },
  };
  let left;
  const repl = {
    exec: async (code) => {
      const output = execFileSync("python", ["-c", ERASE_HARNESS, code, JSON.stringify(tree)]).toString();
      const [count, rest] = output.trim().split(/\r?\n/);
      left = JSON.parse(rest);
      return `${count}\r\n`;
    },
  };

  assert.equal(await eraseFiles(repl), 6);
  assert.deepEqual(left, {});
});
