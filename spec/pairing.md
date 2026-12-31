# Computer-initiated pairing v1

[Payload schema](../schemas/broker/pairing-v1.json) · [Example payload](../examples/pairing.json) ·
[Full exchange including renewal](../examples/scenarios/pairing.json)

1. The browser connects to the predefined local broker listener
   `wss://localhost:8765` on its computer or room terminal server. Bind
   that listener to loopback only. Provision trusted certificates for both
   listeners. Home installations use the same flow.
2. The browser calls `session.create`. The broker returns the client binding
   and a pairing object containing its separately configured, iPad-reachable
   endpoint. Never copy the local listener, browser Host header or client
   address into that object.
3. Display only the UTF-8 JSON serialization of `pairing` as a QR code.
   The iPad scans, validates and connects to the advertised endpoint. Send
   the session ID and pairing token in `session.join`, never in a URL.
4. The broker binds both roles and informs the client. The client negotiates
   `bridge.hello` before robot calls. The iPad cannot initiate session creation.

For manual entry show the exact endpoint, session ID, single-use token and
validity in seconds beside the QR code on request. The iPad's manual v1
form reconstructs the same object with type `mbot2-pairing` and version 1.
Apply identical validation and join rules. A short room code alone cannot
select or authenticate the broker. Clear both displays on join, expiry
or renewal. Do not put a resume token in either display.

## Validation

- Apply the [wire parsing rules](overview.md) and a 4,096-byte ceiling.
  Require the exact schema, version and type. Reject unknown fields and
  malformed or expired data. `expiresIn` is the validity in seconds at issue,
  never a new lifetime starting at scan. Use it for display only. The
  broker enforces the original expiry even on delayed or copied scans.
- Use an absolute `wss://host:port` authority with explicit decimal port
  1–65535. Allow a dotted ASCII DNS hostname (last label starts with a
  letter, no numeric aliases), canonical dotted IPv4 or bracketed IPv6.
  No user info, paths, query, fragments, whitespace, zone IDs or redirects.
  The schema is a lexical filter. Also parse with a strict URL and address
  parser. Reject invalid IP literals, noncanonical numeric aliases, localhost
  and its subdomains, loopback, unspecified, multicast and link-local
  destinations including mapped IPv4 equivalents.
- The broker must validate its configured advertisement. The iPad must
  check the endpoint against allowed school/home destinations or obtain
  explicit informed user approval before connecting. Validate resolved
  addresses and the actual connection destination against policy to
  prevent rebinding. Require a trusted certificate matching the advertised
  hostname or IP. Never downgrade transport security for a scanned code.

## Credentials

Generate independent random session identifiers and bearer credentials
with a cryptographically secure generator. Use at least 128 random bits
per secret encoded as unpadded base64url. Scope pairing tokens to a session,
broker and bridge join. Expire within 120 seconds or at session expiry,
whichever comes first. Spend once, including in simultaneous join races.
Invalidate old tokens immediately on renewal. Use fresh independent resume
tokens scoped to the session and role. Rotate on every successful resume
and revoke on leave or termination. Keep tokens out of logs, URLs and
analytics. Protect stored credentials, compare secrets safely and rate-limit
failed attempts and session creation without treating shared IPs as identity.
See [broker rules](broker.md) and [trust boundaries](architecture.md).
