import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest
import yaml
from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage
from dify_plugin.errors.tool import ToolProviderCredentialValidationError

import shared
from provider.allius import AlliusProvider
from shared import Failure
from tools.redact import RedactTool
from tools.restore import RestoreTool
from unredact import restore

ROOT = Path(__file__).parents[1]
KEY = "sai_test-key"
MESSAGE = ToolInvokeMessage.MessageType


class FakeAllius:
    """A local stand-in for allius.app/v1, recording what it was sent."""

    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.status = 200
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args: Any) -> None:
                pass

            def answer(self, status: int, body: Any) -> None:
                raw = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:
                fake.requests.append({"path": self.path, "headers": dict(self.headers)})
                if self.headers.get("Authorization") != f"Bearer {KEY}":
                    return self.answer(401, {"error": {"message": "bad key"}})
                self.answer(200, {"object": "usage", "used": 3})

            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                fake.requests.append({"path": self.path, "headers": dict(self.headers), "body": body})
                if self.headers.get("Authorization") != f"Bearer {KEY}":
                    return self.answer(401, {"error": {"message": "bad key"}})
                if fake.status != 200:
                    return self.answer(fake.status, {"error": {"message": "model unavailable"}})
                text = body["text"].replace("Sara Whitfield", "Sylvie Nakashima").replace("sara@example.com", "ingrid.sinclair@outlook.com")
                self.answer(200, {"object": "redaction", "text": text, "map": {"Sylvie Nakashima": "Sara Whitfield", "ingrid.sinclair@outlook.com": "sara@example.com"}, "redacted": 2})

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch):
    fake = FakeAllius()
    monkeypatch.setattr(shared, "BASE_URL", fake.url)
    yield fake
    fake.server.shutdown()


def run(tool: type[Tool], key: str = KEY, **parameters: Any) -> tuple[str, dict[str, Any]]:
    """The text and the JSON. Checks that every declared output variable is sent, with the JSON's value."""
    text, found, variables = "", {}, {}
    for each in tool.from_credentials({"api_key": key}).invoke(parameters):
        message: Any = each.message
        if each.type == MESSAGE.TEXT:
            text += message.text
        elif each.type == MESSAGE.JSON:
            found = message.json_object
        elif each.type == MESSAGE.VARIABLE:
            variables[message.variable_name] = message.variable_value
    name = {RedactTool: "redact", RestoreTool: "restore"}[tool]
    declared = yaml.safe_load((ROOT / "tools" / f"{name}.yaml").read_text())["output_schema"]["properties"]
    assert set(declared) == set(variables) and all(found[k] == variables[k] for k in variables)
    return text, found


def test_redact_sends_the_text_and_returns_stand_ins(api: FakeAllius) -> None:
    text, found = run(RedactTool, text="Write to Sara Whitfield at sara@example.com about her refund.")
    assert text == "Write to Sylvie Nakashima at ingrid.sinclair@outlook.com about her refund."
    assert found["redacted_count"] == 2
    assert json.loads(found["map_json"]) == found["map"] == {"Sylvie Nakashima": "Sara Whitfield", "ingrid.sinclair@outlook.com": "sara@example.com"}
    sent = api.requests[-1]
    assert sent["path"] == "/v1/redact" and sent["body"] == {"text": "Write to Sara Whitfield at sara@example.com about her refund."}
    assert sent["headers"]["X-Allius-Source"] == "dify"


def test_redact_options(api: FakeAllius) -> None:
    run(RedactTool, text="Sara Whitfield", mode="legal", organisations=True, strict="true", allow="help@acme.test, Acme\nBeta",
        map='{"Sylvie Nakashima": "Sara Whitfield"}')
    assert api.requests[-1]["body"] == {"text": "Sara Whitfield", "mode": "legal", "organisations": True, "strict": True,
                                        "allow": ["help@acme.test", "Acme", "Beta"], "map": {"Sylvie Nakashima": "Sara Whitfield"}}


def test_round_trip_through_restore(api: FakeAllius) -> None:
    _, found = run(RedactTool, text="Write to Sara Whitfield at sara@example.com")
    reply = "Done. I emailed Sylvie at ingrid.sinclair@outlook.com. Thanks, SYLVIE NAKASHIMA"
    text, restored = run(RestoreTool, text=reply, map=found["map_json"])
    assert text == restored["restored_text"] == "Done. I emailed Sara at sara@example.com. Thanks, SARA WHITFIELD"
    assert len(api.requests) == 1


def test_restore_reads_a_python_form_map() -> None:
    text, _ = run(RestoreTool, text="Hi Sylvie Nakashima", map=str({"Sylvie Nakashima": "Sara Whitfield"}))
    assert text == "Hi Sara Whitfield"


def test_errors_stop_the_text_going_on(api: FakeAllius) -> None:
    with pytest.raises(Failure, match="did not accept this API key") as wrong:
        run(RedactTool, key="sai_wrong-secret", text="Sara Whitfield")
    assert "secret" not in str(wrong.value)
    api.status = 503
    with pytest.raises(Failure, match="could not check the text: model unavailable"):
        run(RedactTool, text="Sara Whitfield")
    with pytest.raises(Failure, match="Enter the text"):
        run(RedactTool, text="  ")
    with pytest.raises(Failure, match="Mode has to be"):
        run(RedactTool, text="x", mode="other")
    with pytest.raises(Failure, match="Copy it again"):
        run(RedactTool, key="sai_a\nb", text="x")


def test_unreachable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shared, "BASE_URL", "http://127.0.0.1:9/v1")
    with pytest.raises(Failure, match="could not be reached.*Nothing was sent"):
        run(RedactTool, text="Sara Whitfield")


def test_bad_maps() -> None:
    for bad in ("not json", "[1, 2]", "{'a': (1"):
        with pytest.raises(Failure):
            run(RestoreTool, text="x", map=bad)


def test_credentials(api: FakeAllius) -> None:
    AlliusProvider()._validate_credentials({"api_key": KEY})
    assert api.requests[-1]["path"] == "/v1/usage"
    with pytest.raises(ToolProviderCredentialValidationError, match="did not accept"):
        AlliusProvider()._validate_credentials({"api_key": "sai_nope"})
    with pytest.raises(ToolProviderCredentialValidationError, match="Enter your Allius API key"):
        AlliusProvider()._validate_credentials({})


@pytest.mark.parametrize(("reply", "want"), [
    ("Sylvie wrote.", "Sara wrote."),
    ("Nakashima's plan", "Whitfield's plan"),
    ("sylvie nakashima", "sara whitfield"),
    ("Sylvies", "Sylvies"),
    ("no stand-ins here", "no stand-ins here"),
])
def test_restore_forms(reply: str, want: str) -> None:
    assert restore(reply, {"Sylvie Nakashima": "Sara Whitfield"}) == want


def test_restore_skips_shared_and_real_halves() -> None:
    mapping = {"Ana Ruiz": "Ana Lopez", "Mark Lee": "Tom Ruiz", "Mark Shaw": "Ken Holt"}
    # "Ana" is the same in both; "Ruiz" is a real surname; "Mark" means two people.
    assert restore("Ana, Ruiz and Mark", mapping) == "Ana, Ruiz and Mark"
    assert restore("Lee and Shaw", mapping) == "Ruiz and Holt"
