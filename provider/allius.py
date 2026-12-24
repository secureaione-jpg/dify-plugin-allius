from typing import Any

from dify_plugin import ToolProvider
from dify_plugin.errors.tool import ToolProviderCredentialValidationError

from shared import Failure, call


class AlliusProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        # Reading the usage sends no text and costs nothing.
        try:
            call(credentials, "GET", "/usage")
        except Failure as error:
            raise ToolProviderCredentialValidationError(str(error)) from None
