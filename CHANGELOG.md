# Changelog

## Classroom extension v1

- Added optional school profile QR v1 and socket-bound classroom registration
  v1 on existing listeners, including room selection, retry and hardware handoff.
- Added independent schemas, shared fixtures and offline conformance checks.
  Hardware 0.2.0, pairing v1, WebKit and legacy session negotiation are unchanged.

## 0.2.0

- Allow certificate-free WS on browser loopback and explicitly trusted
  private LANs. Keep verified WSS and forbid automatic downgrade.
- Extend pairing v1 without adding fields. Define per-role URL rules,
  DNS and peer checks, visible plaintext warnings and endpoint retention
  across renewal and resume.
- Add shared endpoint cases and equivalent WS and WSS session traces.
  Pin `v0.2.0` once released. Older peers may reject WS and still need
  [0.1.0 negotiation](spec/versioning.md) over WSS.

## 0.1.0

Initial application protocol for the original mBot2 firmware.

- Defined a single-message JSON-RPC profile, version negotiation and error codes.
- Specified discovery, a single robot connection, confirmed native overwrites,
  upload outcomes and independent console subscriptions.
- Added remote sessions with pairing payload v1 and separate resume credentials.
- Included Draft 2020-12 schemas, reusable traces and offline conformance checks.
