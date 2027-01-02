"""Offline checks for the release bundle. Run with unittest discovery."""

import json
import re
import unittest
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from jsonschema import Draft202012Validator, ValidationError
from referencing import Registry, Resource

from endpoints import bridge_destination_allowed
from scenario import Scenario

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
EXAMPLES = ROOT / "examples"
BASE = "https://pmg-meine.github.io/mbot2_protocol/0.2.0/schemas/"
CLASSROOM_BASE = "https://pmg-meine.github.io/mbot2_protocol/classroom/v1/"


def parse_json(raw):
    def unique(pairs):
        if len(pairs) != len(dict(pairs)):
            raise ValueError("Duplicate JSON key")
        return dict(pairs)

    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)


def load(path):
    return parse_json(path.read_bytes())


def references(node):
    if isinstance(node, dict):
        if "$ref" in node:
            yield node["$ref"]
        for child in node.values():
            yield from references(child)
    elif isinstance(node, list):
        for child in node:
            yield from references(child)


class Bundle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schemas = {p.relative_to(SCHEMAS).as_posix(): load(p) for p in SCHEMAS.rglob("*.json")}
        cls.registry = Registry().with_resources(
            (schema["$id"], Resource.from_contents(schema)) for schema in cls.schemas.values()
        )
        cls.message = Draft202012Validator(cls.schemas["message.json"], registry=cls.registry)
        cls.pairing = Draft202012Validator(cls.schemas["broker/pairing-v1.json"], registry=cls.registry)
        cls.browser = Draft202012Validator(
            {"$ref": BASE + "common/types.json#/$defs/browserEndpoint"}, registry=cls.registry
        )
        cls.transitions = load(ROOT / "spec/upload-transitions.json")

    def check_result(self, method, result):
        api = method.split(".")[0]
        if api == "session":
            api = "broker"
        ref = f"{BASE}{api}/api.json#/$defs/{method}.result"
        Draft202012Validator({"$ref": ref}, registry=self.registry).validate(result)
        if "pairing" in result:
            self.assertTrue(bridge_destination_allowed(result["pairing"]["endpoint"]))


class Protocol(Bundle):
    def test_schemas(self):
        for path, schema in self.schemas.items():
            with self.subTest(path=path):
                self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
                expected = (CLASSROOM_BASE + path.removeprefix("classroom/")
                            if path.startswith("classroom/") else BASE + path)
                self.assertEqual(schema["$id"], expected)
                Draft202012Validator.check_schema(schema)
                for ref in references(schema):
                    resolved = self.registry.resolver().lookup(urljoin(schema["$id"], ref))
                    Draft202012Validator.check_schema(resolved.contents)

    def test_invalid_messages(self):
        for reason, message in load(EXAMPLES / "invalid/messages.json").items():
            with self.subTest(reason=reason):
                self.assertFalse(self.message.is_valid(message))

    def test_pairing(self):
        for name in ("pairing", "pairing-ws"):
            example = load(EXAMPLES / f"{name}.json")
            self.pairing.validate(example)
            self.assertTrue(bridge_destination_allowed(example["endpoint"]))
        for reason, payload in load(EXAMPLES / "invalid/pairing.json").items():
            with self.subTest(reason=reason):
                self.assertFalse(self.pairing.is_valid(payload))

    def test_endpoints(self):
        cases = load(EXAMPLES / "endpoints.json")
        example = load(EXAMPLES / "pairing.json")
        for endpoint, allowed in cases["browser"].items():
            with self.subTest(browser=endpoint):
                self.assertEqual(self.browser.is_valid(endpoint), allowed)
        for endpoint, allowed in cases["bridge"].items():
            with self.subTest(bridge=endpoint):
                valid = self.pairing.is_valid(dict(example, endpoint=endpoint))
                self.assertEqual(valid and bridge_destination_allowed(endpoint), allowed)

    def test_connections(self):
        example = load(EXAMPLES / "pairing.json")
        for case in load(EXAMPLES / "connections.json"):
            with self.subTest(connection=case):
                endpoint = case["endpoint"]
                self.pairing.validate(dict(example, endpoint=endpoint))
                self.assertTrue(bridge_destination_allowed(endpoint))
                self.assertEqual(bridge_destination_allowed(endpoint, case), case["allowed"])

    def test_pairing_credentials(self):
        for case in load(EXAMPLES / "invalid/joins.json"):
            with self.subTest(case=case["case"]):
                trace = load(EXAMPLES / "scenarios" / (case["scenario"] + ".json"))
                scenario = Scenario(self, self.transitions)
                for step in trace[:case["steps"]]:
                    scenario.accept(step)
                scenario.now += case["elapsedSeconds"]
                join = trace[case["joinIndex"]]
                join["message"]["id"] = "retry"
                self.message.validate(join["message"])
                with self.assertRaisesRegex(AssertionError, "-32012"):
                    scenario.accept(join)

    def test_transport_equivalence(self):
        encrypted = load(EXAMPLES / "scenarios/resume.json")
        plaintext = load(EXAMPLES / "scenarios/resume-ws.json")
        for trace, suffix, scheme in [(encrypted, "", "wss"), (plaintext, "-ws", "ws")]:
            self.assertTrue(trace[0]["endpoint"].startswith(scheme + "://"))
            payload = load(EXAMPLES / f"pairing{suffix}.json")
            self.assertTrue(payload["endpoint"].startswith(scheme + "://"))
            self.assertEqual(trace[1]["message"]["result"]["pairing"], payload)
            for step in trace:
                step.pop("endpoint", None)
                result = step.get("message", {}).get("result", {})
                if "pairing" in result:
                    del result["pairing"]["endpoint"]
        self.assertEqual(encrypted, plaintext)

    def test_independent_transports(self):
        for name, browser in [("resume", "ws://127.0.0.1:8765"), ("resume-ws", "wss://localhost:8765")]:
            with self.subTest(scenario=name, browser=browser):
                trace = load(EXAMPLES / "scenarios" / (name + ".json"))
                trace[0]["endpoint"] = browser
                scenario = Scenario(self, self.transitions)
                for step in trace:
                    scenario.accept(step)
                scenario.finish(name)

    def test_transition_table(self):
        states = self.schemas["program/api.json"]["$defs"]["status"]["properties"]["state"]["enum"]
        self.assertEqual(set(states), self.transitions.keys())
        for destinations in self.transitions.values():
            self.assertLessEqual(set(destinations), self.transitions.keys())
        for before, after in load(EXAMPLES / "invalid/transitions.json"):
            self.assertIn(after, states)
            self.assertNotIn(after, self.transitions[before])

    def test_scenarios(self):
        scenarios = {p.stem: load(p) for p in (EXAMPLES / "scenarios").glob("*.json")}
        required = {
            "local", "discovery", "monitor", "pairing", "resume", "resume-ws", "termination", "incompatible",
            "upload-confirmed", "upload-unverified", "upload-interrupted", "upload-cancelled", "upload-rejected",
        }
        self.assertLessEqual(required, scenarios.keys())
        covered = set()
        for name, trace in scenarios.items():
            with self.subTest(scenario=name):
                scenario = Scenario(self, self.transitions)
                for index, step in enumerate(trace):
                    with self.subTest(step=index):
                        if "message" in step:
                            self.message.validate(step["message"])
                        scenario.accept(step)
                scenario.finish(name)
                covered.update(scenario.methods)
        methods = {
            key.removesuffix(".params")
            for schema in self.schemas.values()
            for key in schema.get("$defs", {}) if key.endswith(".params")
        }
        self.assertEqual(covered, methods)

    def test_invalid_exchanges(self):
        for case in load(EXAMPLES / "invalid/exchanges.json"):
            with self.subTest(case=case["case"]):
                trace = load(EXAMPLES / "scenarios" / (case["scenario"] + ".json"))
                index, *parents, field = case["path"].split("/")[1:]
                node = trace[int(index)]
                for key in parents:
                    node = node[key]
                self.assertIn(field, node)
                self.assertNotEqual(node[field], case["value"])
                node[field] = case["value"]
                self.message.validate(trace[int(index)]["message"])
                scenario = Scenario(self, self.transitions)
                with self.assertRaises((AssertionError, ValidationError)):
                    for step in trace:
                        scenario.accept(step)

    def test_documentation(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        cases = load(EXAMPLES / "endpoints.json")
        deployments = re.findall(r"`(wss?://[^`]+)` \| `(wss?://[^`]+)`", readme)
        self.assertGreaterEqual(len(deployments), 3)
        for browser, bridge in deployments:
            self.assertTrue(cases["browser"][browser])
            self.assertTrue(cases["bridge"][bridge])

        docs = [*ROOT.glob("*.md"), *(ROOT / "spec").glob("*.md"), EXAMPLES / "README.md"]
        text = ""
        for path in docs:
            content = path.read_text(encoding="utf-8")
            text += content
            for link in re.findall(r'\]\(([^)#]+)', content):
                if not urlsplit(link).scheme:
                    self.assertTrue((path.parent / link).exists(), f"{path}: {link}")
        for schema in self.schemas.values():
            for key in schema.get("$defs", {}):
                if key.endswith(".params"):
                    self.assertIn(f"`{key.removesuffix('.params')}`", text)
        for code in self.schemas["common/error.json"]["properties"]["code"]["enum"]:
            self.assertIn(f"| {code} |", text)
