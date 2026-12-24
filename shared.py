import ast
import json
import re
from typing import Any

import httpx

BASE_URL = "https://allius.app/v1"
TIMEOUT = httpx.Timeout(30.0, connect=10.0)
MODES = ("general", "medical", "legal", "finance")


class Failure(Exception):
    pass


def call(credentials: dict[str, Any], method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    key = str(credentials.get("api_key") or "").strip()
    if not key:
        raise Failure("Enter your Allius API key.")
    if any(ch.isspace() for ch in key):
        raise Failure("The API key has a space or a line break in it. Copy it again from allius.app/console.")
    try:
        response = httpx.request(
            method,
            BASE_URL + path,
            json=body,
            headers={"Authorization": f"Bearer {key}", "X-Allius-Source": "dify"},
            timeout=TIMEOUT,
        )
    except httpx.HTTPError as error:
        raise Failure(f"Allius could not be reached ({type(error).__name__}). Nothing was sent to the model.") from None
    if response.status_code == 401:
        raise Failure("Allius did not accept this API key. Check it at allius.app/console.")
    if response.status_code == 429:
        raise Failure("Allius says too many requests. Wait a moment and try again.")
    try:
        data = response.json()
    except ValueError:
        data = {}
    if response.status_code >= 400:
        message = data.get("error", {}).get("message") if isinstance(data.get("error"), dict) else data.get("error")
        raise Failure(f"Allius could not check the text: {message or f'HTTP {response.status_code}'}.")
    if not isinstance(data, dict):
        raise Failure("Allius sent an answer this plugin does not understand.")
    return data


def read_map(value: Any) -> dict[str, str]:
    if value is None or value == "":
        return {}
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            # A workflow can turn an object into its Python form, with single quotes.
            try:
                value = ast.literal_eval(value)
            except (ValueError, SyntaxError, MemoryError, RecursionError):
                raise Failure("The map is not valid JSON. Pass the map_json output of the Redact tool.") from None
    if not isinstance(value, dict):
        raise Failure("The map has to be a JSON object of stand-in to real value.")
    return {str(k): v for k, v in value.items() if isinstance(v, str)}


def words(value: Any) -> list[str]:
    if isinstance(value, list):
        items = value
    else:
        text = str(value or "").strip()
        if text.startswith("["):
            try:
                items = json.loads(text)
            except ValueError:
                items = text.split(",")
        else:
            items = re.split(r"[,\n]", text)
    return [str(each).strip() for each in items if str(each).strip()]


def flag(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "on")
    return bool(value)
