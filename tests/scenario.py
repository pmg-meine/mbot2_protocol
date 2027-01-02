"""Cross-message assertions for the reference traces, not a broker or robot."""

import json


class Scenario:
    def __init__(self, check, transitions):
        self.check = check
        self.transitions = transitions
        self.pending = {}
        self.ids = set()
        self.methods = set()
        self.initialized = False
        self.session = None
        self.online = set()
        self.tokens = {}
        self.endpoints = {}
        self.broker_limit = 1048576
        self.pairing = None
        self.pairing_deadline = 0
        self.now = 0
        self.scan = None
        self.discovered = set()
        self.connection = None
        self.link_state = None
        self.subscription = None
        self.upload = None
        self.state = None
        self.progress = 0
        self.limit = 4096

    def accept(self, step):
        if "disconnect" in step:
            role = step["disconnect"]
            self.online.remove(role)
            self.pairing = None
            self.initialized = False
            self.scan = self.subscription = None
            self.pending.clear()
            return
        sender, target, msg = step["from"], step["to"], step["message"]
        size = len(json.dumps(msg, ensure_ascii=False, separators=(",", ":")).encode())
        bootstrap = "broker" in (sender, target) or not self.initialized
        self.check.assertLessEqual(size, 4096 if bootstrap else self.limit)
        if "method" not in msg:
            self.check.assertIn(msg["id"], self.pending)
            source, destination, name, params = self.pending.pop(msg["id"])
            self.check.assertEqual((sender, target), (destination, source))
            if "result" in msg:
                result = msg["result"]
                self.check.check_result(name, result)
                self.success(name, params, result, source)
            elif name == "bridge.hello":
                self.check.assertNotIn("0.2.0", params["versions"])
                self.check.assertEqual(msg["error"]["code"], -32001)
            elif name == "program.upload.cancel":
                self.check.assertEqual(msg["error"]["code"], -32016)
                self.check.assertIn(self.state, {"finalizing", "transferCompleted", "restarting", "reconnecting"})
            else:
                self.check.fail(f"Unexpected error for {name}")
            return

        name, params = msg["method"], msg["params"]
        self.methods.add(name)
        request = "id" in msg
        if name.startswith("session."):
            self.check.assertEqual(target if request else sender, "broker")
            participant = sender if request else target
            self.check.assertIn(participant, {"client", "bridge"})
            if name != "session.create":
                self.check.assertEqual(params["sessionId"], self.session)
            if name == "session.create":
                self.check.assertEqual(sender, "client")
                self.check.browser.validate(step["endpoint"])
                self.endpoints[sender] = step["endpoint"]
            elif name == "session.join":
                self.check.assertEqual(sender, "bridge")
                self.check.assertEqual(step["endpoint"], self.endpoints["bridge"])
                self.check.assertTrue(
                    self.pairing is not None and params["pairingToken"] == self.pairing
                    and self.now < self.pairing_deadline,
                    "-32012 invalid, spent or expired pairing credential",
                )
            elif name == "session.resume":
                self.check.assertEqual(step["endpoint"], self.endpoints[sender])
            else:
                self.check.assertIn(participant, self.online)
        else:
            if self.session:
                self.check.assertEqual(self.online, {"client", "bridge"})
            self.check.assertEqual((sender, target), ("client", "bridge") if request else ("bridge", "client"))
            if name != "bridge.hello":
                self.check.assertTrue(self.initialized, name)
            else:
                self.check.assertFalse(self.initialized)
        if request:
            self.check.assertNotIn(msg["id"], self.ids)
            self.ids.add(msg["id"])
            self.pending[msg["id"]] = sender, target, name, params
        else:
            self.notify(name, params)

    def session_success(self, name, p, r, sender):
        if "versions" in p:
            self.check.assertIn(r["version"], p["versions"])
            self.check.assertNotIn(r["resumeToken"], self.tokens.values())
            self.check.assertNotIn(sender, self.online)
            if name == "session.create":
                self.check.assertIsNone(self.session)
                self.session = r["sessionId"]
                self.broker_limit = r["maxMessageBytes"]
            elif name == "session.join":
                self.check.assertIn("client", self.online)
                self.check.assertEqual(p["pairingToken"], self.pairing)
                self.pairing = None
            elif name == "session.resume":
                self.check.assertEqual(sender, p["role"])
                self.check.assertEqual(p["resumeToken"], self.tokens[sender])
            self.check.assertEqual(r["sessionId"], self.session)
            self.check.assertEqual(r["maxMessageBytes"], self.broker_limit)
            self.tokens[sender] = r["resumeToken"]
            self.online.add(sender)
        if "pairing" in r:
            self.check.assertEqual(sender, "client")
            self.check.assertNotIn("bridge", self.tokens)
            self.check.assertEqual(r["pairing"]["sessionId"], self.session)
            endpoint = r["pairing"]["endpoint"]
            self.check.assertEqual(self.endpoints.setdefault("bridge", endpoint), endpoint)
            self.check.assertNotEqual(self.pairing, r["pairing"]["pairingToken"])
            self.pairing = r["pairing"]["pairingToken"]
            self.pairing_deadline = self.now + r["pairing"]["expiresIn"]
        if name == "session.leave":
            self.online.remove(sender)
            del self.tokens[sender]
            self.initialized = False
        if name == "session.close":
            self.check.assertEqual(sender, "client")

    def success(self, name, p, r, sender):
        if name.startswith("session."):
            self.session_success(name, p, r, sender)
        elif name == "bridge.hello":
            self.check.assertIn(r["version"], p["versions"])
            self.initialized = True
            self.limit = min(self.broker_limit, p["limits"]["maxMessageBytes"], r["limits"]["maxMessageBytes"])
            self.caps = r["capabilities"]
        elif name == "robot.scan.start":
            self.check.assertIsNone(self.scan)
            self.check.assertIsNone(self.connection)
            self.scan = r["scanId"]
            self.discovered.clear()
        elif name == "robot.scan.stop":
            self.check.assertEqual(p["scanId"], self.scan)
        elif name == "robot.connect":
            self.check.assertIsNone(self.connection)
            self.check.assertIsNone(self.scan)
            self.check.assertIn(p["robotId"], self.discovered)
            self.check.assertEqual(r["robotId"], p["robotId"])
            self.connection = r
            self.link_state = "connecting"
        elif name == "robot.getStatus":
            self.check.assertEqual(r["scanId"], self.scan)
            active = dict(self.connection, state=self.link_state) if self.connection else None
            self.check.assertEqual(r["connection"], active)
        elif name == "robot.disconnect":
            self.check.assertEqual(p, self.connection)
        elif name == "program.upload":
            if self.upload:
                self.check.assertEqual(p, self.upload)
            else:
                self.check.assertEqual(self.link_state, "connected")
                self.check.assertEqual(p["robotId"], self.connection["robotId"])
                self.check.assertIn(p["language"], self.caps["languages"])
                self.total = len(p["source"].encode())
                self.check.assertLessEqual(self.total, self.caps["maxProgramBytes"])
                self.upload = p
                self.state = "awaitingConfirmation"
            self.check_status(r)
        elif name.startswith("program.upload."):
            self.check.assertEqual(p["uploadId"], self.upload["uploadId"])
            self.check_status(r, "cancelled" if name.endswith(".cancel") else self.state)
        elif name == "console.subscribe":
            self.check.assertEqual(self.link_state, "connected")
            self.check.assertIsNone(self.subscription)
            self.check.assertEqual(p["robotId"], self.connection["robotId"])
            self.subscription = r["subscriptionId"]
        elif name == "console.unsubscribe":
            self.check.assertEqual(p["subscriptionId"], self.subscription)
            self.subscription = None

    def check_status(self, snapshot, expected=None):
        for key in ("robotId", "uploadId"):
            self.check.assertEqual(snapshot[key], self.upload[key])
        self.check.assertEqual(snapshot["state"], expected or self.state)

    def notify(self, name, p):
        if name == "session.participantChanged":
            self.check.assertEqual(p["role"] in self.online, p["state"] in {"joined", "resumed"})
        elif name == "session.closed":
            self.online.clear()
            self.session = None
            self.initialized = False
        elif name == "bridge.capabilitiesChanged":
            self.caps = p
        elif name in {"robot.discovered", "robot.discoveryUpdated"}:
            self.check.assertEqual(p["scanId"], self.scan)
            robot = p["robot"]["robotId"]
            self.check.assertEqual(robot in self.discovered, name == "robot.discoveryUpdated")
            self.discovered.add(robot)
        elif name == "robot.scan.completed":
            self.check.assertEqual(p["scanId"], self.scan)
            self.scan = None
        elif "connectionId" in p:
            for key in ("connectionId", "robotId"):
                self.check.assertEqual(p[key], self.connection[key])
            if name == "robot.disconnected":
                if p["reason"] == "requested":
                    self.check.assertFalse(p["willReconnect"])
                self.link_state = "reconnecting" if p["willReconnect"] else None
            elif name == "robot.connectionFailed":
                self.check.assertIn(self.link_state, {"connecting", "reconnecting"})
                self.link_state = None
            else:
                expected = "reconnecting" if name.startswith("robot.reconnect") else "connecting"
                self.check.assertEqual(self.link_state, expected)
                if name in {"robot.connected", "robot.reconnected"}:
                    self.link_state = "connected"
            if self.link_state is None:
                self.connection = self.subscription = None
        elif name == "console.output":
            self.check.assertEqual(self.link_state, "connected")
            self.check.assertEqual(p["subscriptionId"], self.subscription)
            self.check.assertLessEqual(len(p["text"].encode()), 4096)
        elif name == "program.upload.progress":
            self.check.assertEqual(p["uploadId"], self.upload["uploadId"])
            self.check.assertEqual(self.state, "transferring")
            self.check.assertEqual(p["totalBytes"], self.total)
            self.check.assertLessEqual(self.progress, p["transferredBytes"])
            self.progress = p["transferredBytes"]
            self.check.assertLessEqual(self.progress, self.total)
        elif name == "program.upload.status":
            self.check.assertIn(p["state"], self.transitions[self.state])
            self.state = p["state"]
            self.check_status(p)

    def finish(self, name):
        self.check.assertFalse(self.pending)
        expected = {
            "upload-confirmed": "executionConfirmed", "upload-unverified": "executionUnverified",
            "upload-interrupted": "failed", "upload-cancelled": "cancelled", "upload-rejected": "rejected",
        }
        self.check.assertEqual(self.state, expected.get(name))
        self.check.assertEqual(self.initialized, name not in {"termination", "incompatible"})
        required = {
            "monitor": "console.output", "discovery": "robot.connected", "pairing": "session.join",
            "resume": "session.resume", "resume-ws": "session.resume",
            "termination": "session.closed", "incompatible": "bridge.hello",
        }
        if name in required:
            self.check.assertIn(required[name], self.methods)
