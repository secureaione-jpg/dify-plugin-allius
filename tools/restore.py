from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from unredact import restore
from shared import read_map


class RestoreTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        reply = str(tool_parameters.get("text") or "")
        restored = restore(reply, read_map(tool_parameters.get("map")))
        yield self.create_text_message(restored)
        yield self.create_json_message({"restored_text": restored})
        yield self.create_variable_message("restored_text", restored)
