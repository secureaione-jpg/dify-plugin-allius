from collections.abc import Generator
import json
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from shared import MODES, Failure, call, flag, read_map, words


class RedactTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        text = str(tool_parameters.get("text") or "")
        if not text.strip():
            raise Failure("Enter the text to redact.")
        body: dict[str, Any] = {"text": text}
        mode = str(tool_parameters.get("mode") or "general")
        if mode not in MODES:
            raise Failure(f"Mode has to be one of {', '.join(MODES)}.")
        if mode != "general":
            body["mode"] = mode
        if flag(tool_parameters.get("organisations")):
            body["organisations"] = True
        if flag(tool_parameters.get("strict")):
            body["strict"] = True
        allow = words(tool_parameters.get("allow"))
        if allow:
            body["allow"] = allow
        earlier = read_map(tool_parameters.get("map"))
        if earlier:
            body["map"] = earlier

        data = call(self.runtime.credentials, "POST", "/redact", body)
        redacted = data.get("text")
        if not isinstance(redacted, str):
            raise Failure("Allius sent no redacted text, so nothing goes on to the model.")
        mapping = read_map(data.get("map"))
        count = data.get("redacted")
        count = count if isinstance(count, int) else len(mapping)

        map_json = json.dumps(mapping, ensure_ascii=False)
        out = {"redacted_text": redacted, "map": mapping, "map_json": map_json, "redacted_count": count}
        yield self.create_text_message(redacted)
        yield self.create_json_message(out)
        for name, value in out.items():
            yield self.create_variable_message(name, value)
