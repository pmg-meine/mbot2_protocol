"""Offline classroom v1 fixtures. No sockets, location services or hardware."""

import json
from ipaddress import ip_address

import qrcode
from jsonschema import Draft202012Validator, ValidationError

from endpoints import bridge_destination_allowed, bridge_host, normalize
from scenario import Scenario
from test_protocol import Bundle, CLASSROOM_BASE, EXAMPLES, load, parse_json

CLASSROOM = EXAMPLES / "classroom"
TRANSIENT = {-32603, -32017, -32022}


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def replace(document, case):
    """Add or replace one member using the simple pointers in these fixtures."""
    *parents, field = case["path"].split("/")[1:]
    for key in parents:
        document = document[int(key) if isinstance(document, list) else key]
    document[int(field) if isinstance(document, list) else field] = case["value"]


def validate_school(raw, schema):
    if len(raw) > 2048:
        raise ValueError("Oversized QR")
    school = parse_json(raw)
    schema.validate(school)
    if any(len(ssid.encode("utf-8")) > 32 for ssid in school["wifi_ssids"]):
        raise ValueError("Oversized SSID")
    ids, destinations = set(), set()
    for room in school["classrooms"]:
        endpoint = room["broker"]
        if not bridge_destination_allowed(endpoint, lan_only=True):
            raise ValueError("Invalid school endpoint")
        host, port = endpoint.split("://")[1].rsplit(":", 1)
        destination = bridge_host(host), port
        if room["id"] in ids or destination in destinations:
            raise ValueError("Ambiguous room")
        ids.add(room["id"])
        destinations.add(destination)
    return school


def validate_profiles(profiles, list_schema, school_schema):
    list_schema.validate(profiles)
    if len({school["id"] for school in profiles}) != len(profiles):
        raise ValueError("Duplicate school ID")
    for school in profiles:
        validate_school(compact(school), school_schema)


class Classroom(Bundle):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.school_schema = Draft202012Validator(cls.schemas["classroom/school-v1.json"], registry=cls.registry)
        cls.registration = Draft202012Validator(cls.schemas["classroom/registration-v1.json"], registry=cls.registry)
        cls.school = validate_school((CLASSROOM / "school-v1.json").read_bytes(), cls.school_schema)
        cls.room = cls.school["classrooms"][0]

    def test_broker_profiles(self):
        schema = Draft202012Validator(
            {"$ref": CLASSROOM_BASE + "school-v1.json#/$defs/profiles"}, registry=self.registry
        )
        # Room IDs are scoped to a school. A replacement cannot coexist with the original.
        other = dict(self.school, id="school-2", name="Another School")
        validate_profiles([self.school, other], schema, self.school_schema)
        with self.assertRaisesRegex(ValueError, "Duplicate school ID"):
            validate_profiles([self.school, dict(other, id=self.school["id"])], schema, self.school_schema)
        self.assertFalse(self.school_schema.is_valid([self.school]))

    def test_school_qr(self):
        self.assertFalse(self.pairing.is_valid(self.school))
        for name in ("pairing", "pairing-ws"):
            self.assertFalse(self.school_schema.is_valid(load(EXAMPLES / f"{name}.json")))
        school = load(CLASSROOM / "school-v1.json")
        # Use real compact, multibyte data to reach the inclusive byte boundary.
        school["wifi_ssids"] = ["é" * 16]
        while len(compact(school)) < 2048:
            i = len(school["classrooms"])
            school["classrooms"].append({
                "id": f"room-{i}", "name": "A" * 128, "broker": f"ws://10.1.1.{i}:8766"
            })
        last = school["classrooms"][-1]
        last["name"] = last["name"][:128 - (len(compact(school)) - 2048)]
        self.assertEqual(len(compact(school)), 2048)
        for profile in (self.school, school):
            raw = compact(profile)
            self.assertEqual(validate_school(raw, self.school_schema), profile)
            qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M)
            qr.add_data(raw, optimize=0)
            qr.make(fit=True)
            self.assertLessEqual(qr.version, 40)
        with self.assertRaises(ValueError):
            validate_school(compact(school) + b" ", self.school_schema)

    def test_invalid_schools(self):
        for case in load(CLASSROOM / "invalid-schools.json"):
            with self.subTest(case=case["case"]):
                if "raw" in case:
                    raw = case["raw"].encode()
                else:
                    school = load(CLASSROOM / "school-v1.json")
                    replace(school, case)
                    raw = compact(school)
                with self.assertRaises((ValueError, ValidationError)):
                    validate_school(raw, self.school_schema)
        for prefix in (b"\xef\xbb\xbf", b"\xff"):
            with self.assertRaises(ValueError):
                validate_school(prefix + compact(self.school), self.school_schema)

    def test_selection(self):
        cases = load(CLASSROOM / "selection.json")
        for case in cases["interfaces"]:
            local = {normalize(ip_address(ip)) for ip in case["addresses"]}
            matches = [r["id"] for r in self.school["classrooms"]
                       if bridge_host(r["broker"].split("://")[1].rsplit(":", 1)[0]) in local]
            self.assertEqual(matches, case["matches"])
        for case in cases["network"]:
            self.assertEqual(case["ssid"] in self.school["wifi_ssids"], case["offerRooms"])
        for case in cases["connections"]:
            school = load(CLASSROOM / "school-v1.json")
            school["classrooms"][0]["broker"] = case["endpoint"]
            validate_school(compact(school), self.school_schema)
            self.assertEqual(bridge_destination_allowed(case["endpoint"], case, lan_only=True), case["allowed"])

    def check_exchange(self, request, response):
        self.registration.validate(request)
        self.registration.validate(response)
        self.assertEqual(request["method"], "classroom.register")
        self.assertEqual(request["id"], response["id"])
        result = response["result"]
        params = request["params"]
        self.assertEqual(result["version"], params["version"])
        if params["kind"] == "ipad":
            for key in ("schoolId", "roomId"):
                self.assertEqual(result[key], params[key])

    def test_registration(self):
        for kind, listener in (("browser", "browser"), ("ipad", "native")):
            request, response = load(CLASSROOM / f"{kind}.json")
            self.check_exchange(request, response)
            self.assertIsNone(self.rejection(request, listener, None))
            self.assertEqual(request["params"]["kind"], kind)
            self.assertEqual(response["result"], {
                "version": 1, "schoolId": self.school["id"], "roomId": self.room["id"], "roomName": self.room["name"]
            })
            for message in (request, response):
                self.assertFalse(self.message.is_valid(message))

    def test_invalid_registration(self):
        for case in load(CLASSROOM / "invalid-registration.json"):
            with self.subTest(case=case["case"]):
                exchange = load(CLASSROOM / (case["source"] + ".json"))
                replace(exchange, case)
                with self.assertRaises((ValidationError, AssertionError)):
                    self.check_exchange(*exchange)

    def rejection(self, request, listener, state):
        if state == "legacy":
            return -32601
        if state == "registered":
            return -32018 if request["method"] == "classroom.register" else -32014
        params = request["params"]
        version = params.get("version")
        if type(version) is int and version != 1:
            return -32001
        if not self.registration.is_valid(request):
            return -32602
        if params["kind"] != ("browser" if listener == "browser" else "ipad"):
            return -32014
        if state == "unavailable":
            return -32022
        if listener == "native" and (params["schoolId"], params["roomId"]) != (self.school["id"], self.room["id"]):
            return -32021
        if state == "full":
            return -32017
        return None

    def test_failures(self):
        for case in load(CLASSROOM / "failures.json"):
            with self.subTest(case=case["case"]):
                request, response = case["request"], case["response"]
                self.registration.validate(response)
                self.assertEqual(response["id"], request["id"])
                code = self.rejection(request, case["listener"], case.get("state"))
                self.assertEqual(response["error"]["code"], code)
                self.assertEqual(case["retry"], code in TRANSIENT)
                if code in {-32001, -32602}:
                    self.assertFalse(self.registration.is_valid(request))

    def test_retry(self):
        backoff = (2, 5, 10, 15)
        stopped = False
        failures = 0
        for event, expected in load(CLASSROOM / "retry.json"):
            delay = None
            if event in {"start", "corrected"}:
                stopped = False
                failures = 0
                delay = 0
            elif event in {"denied", "optOut"} or (isinstance(event, int) and event not in TRANSIENT):
                stopped = True
            elif not stopped:
                if event == "registered":
                    failures = 0
                elif event in {"lost", "networkChanged"}:
                    delay = 0
                else:
                    self.assertIn(event, TRANSIENT | {"refused", "timeout"})
                    delay = backoff[min(failures, len(backoff) - 1)]
                    failures += 1
            self.assertEqual(delay, expected, event)

    def test_lifecycle(self):
        for case in load(CLASSROOM / "lifecycle.json"):
            with self.subTest(case=case["case"]):
                self.replay(case)

    def replay(self, case):
        presence = set()
        hardware = Scenario(self, self.transitions)
        trace = load(EXAMPLES / "scenarios" / (case["trace"] + ".json")) if "trace" in case else []
        cursor = 0
        recovering = False
        for action, rows, clients in case["events"]:
            if isinstance(action, int):
                # Advance the actual 0.2.0 exchange, including offline grace and resume.
                self.assertFalse(recovering)
                self.assertLess(cursor, action)
                self.assertLessEqual(action, len(trace))
                for step in trace[cursor:action]:
                    hardware.accept(step)
                    if hardware.session:
                        self.assertTrue(presence.isdisjoint(hardware.tokens))
                cursor = action
            elif action == "restart":
                recovering = hardware.session is not None
                hardware = Scenario(self, self.transitions)
                presence.clear()
            elif action == "recoveryEnded":
                self.assertTrue(recovering)
                recovering = False
            else:
                kind, event = action.split(".")
                role = {"browser": "client", "ipad": "bridge"}[kind]
                if event == "register":
                    self.assertFalse(recovering)
                    self.assertNotIn(role, presence)
                    if hardware.session:
                        self.assertNotIn(role, hardware.tokens)
                    self.check_exchange(*load(CLASSROOM / f"{kind}.json"))
                    presence.add(role)
                else:
                    self.assertIn(event, ("close", "stale"))
                    presence.remove(role)
            self.assertEqual(len(presence) + int(hardware.session is not None), rows, action)
            self.assertEqual(len(presence) + len(hardware.online), clients, action)
        self.assertEqual(cursor, len(trace))
