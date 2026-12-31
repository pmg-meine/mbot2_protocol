# Participants and transports

A **client** initiates commands and presents results. A **bridge** owns the
physical connection, permissions, native confirmation and operation state.
A **broker** pairs participants and routes traffic. Only the bridge interacts
with the robot. A simulator can implement the same bridge contract.

```text
local     client  <-------- local adapter -------->  bridge  <-->  robot
remote    client  <-->  broker  <----------------->  bridge  <-->  robot
```

An adapter MUST provide ordered, reliable, bidirectional delivery of complete
messages within a live connection, signal loss and enforce size limits.
Frame boundaries, fragmentation, transport pings and physical robot packets
are outside this contract. A local adapter can use WKWebView messages.
A remote adapter can use one WebSocket text message per JSON object.

In either topology the logical peers for `bridge.*`, `robot.*`, `program.*`
and `console.*` are the client and bridge. Only the remote topology uses
`session.*`. After pairing the broker forwards application messages without
adding a wrapper, replacing IDs or translating methods. See
[routing](broker.md) for response correlation and access control.

## Trust boundaries

- Bind a local channel to one trusted top-level application origin and a
  single bridge. Revoke it on navigation, origin change or teardown. Deny
  untrusted frames access to native controls.
- Use authenticated, encrypted network channels, including loopback in this
  deployment profile. Verify certificates and hostnames. Configure an exact
  browser Origin allowlist (scheme, host and port), check the Host header
  and reject missing, opaque or disallowed browser origins before allocating
  sessions. Keep the native listener separate and require its credentials.
- The broker terminates the two secure connections and can see source code
  and output. Trust and administer it accordingly. Never log source, console
  text, QR payloads or credentials. Authorize every message against the
  channel's bound role and session. Treat even paired input as untrusted.
- Enforce [wire limits](overview.md), rate limits, bounded queues and
  per-participant quotas before expensive work. Render text as inert data.
  Never execute supplied source in the broker or native application. The
  bridge MUST obtain [native confirmation](program.md) for each new upload.

Implementation guidance includes the OWASP [WebSocket security](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html)
and [session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
cheat sheets.
