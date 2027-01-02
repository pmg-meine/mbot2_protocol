# mBot2 application protocol 0.2.0

A web client controls one mBot2 through a native bridge. The same JSON-RPC
messages work in a local web view and through a classroom or home broker.
This repository specifies the application interface above the original
CyberPi firmware. It contains no transport code or device drivers.

Start with the [local handshake](examples/scenarios/local.json) or follow
computer-initiated pairing over [WS](examples/scenarios/resume-ws.json)
or [WSS](examples/scenarios/resume.json) through reconnection and the
first robot status query. Each trace includes the actual wire messages.

| Implementing | Read |
| --- | --- |
| Any participant | [Architecture](spec/architecture.md), [wire profile](spec/overview.md), [lifecycle](spec/lifecycle.md), [errors](spec/errors.md) |
| Client and bridge | [Negotiation](spec/bridge.md), [discovery and connection](spec/robot.md), [upload](spec/program.md), [console](spec/console.md) |
| Remote participant | [Sessions and routing](spec/broker.md), [QR and manual pairing](spec/pairing.md) |
| Classroom deployment | [School setup and registration v1](spec/classroom.md), [shared classroom fixtures](examples/classroom/) |
| Release integration | [Compatibility and model generation](spec/versioning.md), [changelog](CHANGELOG.md) |

## Deployment

The PMG Digital Toolbox stays on HTTPS. Configure the two WebSocket
endpoints independently. These examples use the default ports.

| Installation | Browser → broker | iPad → broker |
| --- | --- | --- |
| Trusted home | `ws://127.0.0.1:8765` | `ws://192.168.1.23:8766` |
| Isolated classroom | `ws://127.0.0.1:8765` | `ws://10.0.0.15:8766` |
| Encrypted | `wss://localhost:8765` | `wss://broker.school.example:8766` |

- **Home.** A student installs the broker on their computer, configures its
  reachable LAN address, opens the hosted application and scans its QR code
  on an iPad on the same explicitly trusted network.
- **Classroom.** The administrator explicitly enables WS on a trusted,
  isolated classroom network. One broker on the terminal server serves
  independent browser sessions. Each student creates a separate session
  and pairs their own iPad. Neither WS installation requires certificates.
- **Encrypted.** Keep existing WSS configurations with trusted certificates
  matching each endpoint. Use WSS on shared or untrusted networks.

WS exposes credentials and traffic to interception and modification.
See the [trust boundaries](spec/architecture.md) and
[endpoint checks](spec/pairing.md). Consumers MUST verify browser support,
mixed content policy and local network permissions for WebSockets from
the HTTPS page to loopback. Report blocked connections. Never automatically
retry WSS as WS.

## Optional classroom presence

The [classroom v1 extension](spec/classroom.md) lets a teacher see standalone
simulator tabs and unpaired iPads without creating hardware sessions. Deploy
the [demo profile](examples/classroom/school-v1.json) on two terminal servers
and issue one school QR. Each server selects its room by local address.
Chrome uses loopback. The iPad matches Wi-Fi locally and asks which room to
join. Registration works without a robot and pauses during explicit hardware
pairing and recovery. Hardware-only clients need no changes.

## Use the bundle

Pin the reviewed release commit for `v0.2.0` when tagged.
[Older consumers](spec/versioning.md) may reject WS before joining.
Keep the [schemas directory](schemas/) together and register each document by its
absolute `$id` locally. No schema download is required. Validate a message
against [message.json](schemas/message.json), then check the exact response
type using the outstanding request as described in the [profile](spec/overview.md).
For hardware QR data use [pairing-v1.json](schemas/broker/pairing-v1.json) and
the [runtime endpoint checks](spec/pairing.md).
For classroom v1 use the separate [school](schemas/classroom/school-v1.json)
and [registration](schemas/classroom/registration-v1.json) schemas.
Use the [fixtures](examples/) directly in any language.

## Verify locally

With Python 3.11 or newer, from this directory run

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r tests/requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

After dependency installation the checks run offline. They inspect every
schema and reference, replay the examples, reject negative cases and check
local documentation links and API coverage. No broker, simulator or robot
is needed. These are contract tests. Timing, permission dialogs, DNS,
certificate handling and actual execution evidence need integration tests
in the consuming projects.
