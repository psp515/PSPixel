import assert from "node:assert/strict";
import test from "node:test";

import { CERT_MAX_BYTES } from "../../docs/public/installer/const.js";
import { certProblem, isValidCertName } from "../../docs/public/installer/repl.js";

test("accepts plain basenames", () => {
  assert.equal(isValidCertName("ca.pem"), true);
  assert.equal(isValidCertName("broker-root_2.der"), true);
});

test("rejects traversal, separators, and tricky names", () => {
  for (const name of ["", ".", "..", "../ca.pem", "certs/ca.pem", "ca\\pem", "ca pem", "café.pem", "a".repeat(65)]) {
    assert.equal(isValidCertName(name), false, name);
  }
});

test("certProblem accepts .der and .pem in any case", () => {
  for (const name of ["ca.der", "ca.pem", "CA.DER", "ca.v2.Pem"]) {
    assert.equal(certProblem({ name, size: 100 }), null, name);
  }
});

test("certProblem rejects every other file type and says what is accepted", () => {
  for (const name of ["ca.cert", "ca.crt", "ca.cer", "ca.pem.txt", "ca", "pem"]) {
    assert.match(certProblem({ name, size: 100 }), /only \.der and \.pem/, name);
  }
});

test("certProblem rejects unsafe names and oversized files", () => {
  assert.match(certProblem({ name: "my ca.pem", size: 100 }), /letters, digits/);
  assert.match(certProblem({ name: "ca.pem", size: CERT_MAX_BYTES + 1 }), /too large/);
  assert.equal(certProblem({ name: "ca.pem", size: CERT_MAX_BYTES }), null);
});
