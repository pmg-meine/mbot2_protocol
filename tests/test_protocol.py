"""Offline checks for the release bundle. Run with unittest discovery."""

import ipaddress
import json
import re
import unittest
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from jsonschema import Draft202012Validator, ValidationError
from referencing import Registry, Resource

from scenario import Scenario

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
EXAMPLES = ROOT / "examples"
BASE = "https://pmg-meine.github.io/mbot2_protocol/0.1.0/schemas/"


def load(path):
    def unique(pairs):
        if len(pairs) != len(dict(pairs)):
            raise ValueError(f"Duplicate key in {path}")
        return dict(pairs)

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def references(node):
    if isinstance(node, dict):
        if "$ref" in node:
            yield node["$ref"]
        for child in node.values():
            yield from references(child)
    elif isinstance(node, list):
        for child in node:
            yield from references(child)


def endpoint_allowed(endpoint):
    """Literal checks only. Policy and DNS resolution belong to the transport."""
    url = urlsplit(endpoint)
    host = url.hostname
    if not host or len(host) > 253 or host == "localhost" or host.endswith(".localhost"):
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        # Reject numeric host aliases and noncanonical IPv4 syntax.
        return host.rsplit(".", 1)[-1][0].isalpha()
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return not (address.is_loopback or address.is_unspecified or address.is_multicast or address.is_link_local)


class Protocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schemas = {p.relative_to(SCHEMAS).as_posix(): load(p) for p in SCHEMAS.rglob("*.json")}
        cls.registry = Registry().with_resources(
            (schema["$id"], Resource.from_contents(schema)) for schema in cls.schemas.values()
        )
        cls.message = Draft202012Validator(cls.schemas["message.json"], registry=cls.registry)
        cls.pairing = Draft202012Validator(cls.schemas["broker/pairing-v1.json"], registry=cls.registry)
        cls.transitions = load(ROOT / "spec/upload-transitions.json")

    def test_schemas(self):
        for path, schema in self.schemas.items():
            with self.subTest(path=path):
                self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
                self.assertEqual(schema["$id"], BASE + path)
                Draft202012Validator.check_schema(schema)
                for ref in references(schema):
                    resolved = self.registry.resolver().lookup(urljoin(schema["$id"], ref))
                    Draft202012Validator.check_schema(resolved.contents)

    def test_invalid_messages(self):
        for reason, message in load(EXAMPLES / "invalid/messages.json").items():
            with self.subTest(reason=reason):
                self.assertFalse(self.message.is_valid(message))

    def test_pairing(self):
        example = load(EXAMPLES / "pairing.json")
        self.pairing.validate(example)
        self.assertTrue(endpoint_allowed(example["endpoint"]))
        for reason, payload in load(EXAMPLES / "invalid/pairing.json").items():
            with self.subTest(reason=reason):
                self.assertFalse(self.pairing.is_valid(payload))
        for host in ["192.168.10.11", "[fd00::33]", "room.example"]:
            url = f"wss://{host}:8766"
            self.pairing.validate(dict(example, endpoint=url))
            self.assertTrue(endpoint_allowed(url))
        for host in ["[0:0:0:0:0:0:0:1]", "[::ffff:7f00:1]", "1.2.3.999", "room.localhost", "127.1"]:
            self.assertFalse(endpoint_allowed(f"wss://{host}:8766"))

    def test_transition_table(self):
        states = self.schemas["program/api.json"]["$defs"]["status"]["properties"]["state"]["enum"]
        self.assertEqual(set(states), self.transitions.keys())
        for destinations in self.transitions.values():
            self.assertLessEqual(set(destinations), self.transitions.keys())
        for before, after in load(EXAMPLES / "invalid/transitions.json"):
            self.assertIn(after, states)
            self.assertNotIn(after, self.transitions[before])

    def check_result(self, method, result):
        api = method.split(".")[0]
        if api == "session":
            api = "broker"
        ref = f"{BASE}{api}/api.json#/$defs/{method}.result"
        Draft202012Validator({"$ref": ref}, registry=self.registry).validate(result)
        if "pairing" in result:
            self.assertTrue(endpoint_allowed(result["pairing"]["endpoint"]))

    def test_scenarios(self):
        scenarios = {p.stem: load(p) for p in (EXAMPLES / "scenarios").glob("*.json")}
        required = {
            "local", "discovery", "monitor", "pairing", "resume", "termination", "incompatible",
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
