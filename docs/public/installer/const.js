// Every hardcoded endpoint, id and limit the installer depends on.

export const OWNER = "psp515";
export const REPO = "PSPixel";

export const GITHUB_API = "https://api.github.com";
export const GITHUB_RAW = "https://raw.githubusercontent.com";

// Last-resort firmware when neither the picked ref nor `main` has a
// MICROPYTHON_VERSION pin (a tag cut before that file existed) - bump this in
// step with the repo-root MICROPYTHON_VERSION file so it doesn't drift.
export const DEFAULT_FIRMWARE_URL =
  "https://micropython.org/resources/firmware/RPI_PICO_W-20260824-v1.29.0.uf2";

// A firmware .uf2 is written straight to the board's flash - only accept URLs
// under the official MicroPython download path (a compromised branch, token or
// tricked user can otherwise point MICROPYTHON_VERSION at any host).
export const FIRMWARE_URL_PREFIX = "https://micropython.org/resources/firmware/";

export const USB_VENDOR_ID = 0x2e8a;
export const USB_PRODUCT_ID = 0x0003;

// What an update replaces - every path isDeviceFile() in source.js lets into the
// bundle starts with one of these.
export const CODE_PATHS = ["main.py", "src", "lib"];

// Clears WATCHDOG CTRL.ENABLE on the RP2040 (0x40058000, through the
// write-to-clear alias at +0x3000).
export const RP2040_WATCHDOG_CTRL_CLEAR = 0x4005b000;
export const RP2040_WATCHDOG_ENABLE_BIT = 30;

export const CERT_MAX_BYTES = 16 * 1024; // matches CERT_MAX_BYTES in src/channels/webapi.py

export const DEFAULT_BRANCH = "main";

export function apiUrl(path) {
  return `${GITHUB_API}/repos/${OWNER}/${REPO}/${path}`;
}

export function rawUrl(ref, path) {
  return `${GITHUB_RAW}/${OWNER}/${REPO}/${encodeURIComponent(ref)}/${path}`;
}
