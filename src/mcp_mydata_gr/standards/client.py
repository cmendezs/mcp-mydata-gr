"""AADE myDATA ERP and digital delivery note client.

Credentials come from ``MYDATA_USER_ID`` and ``MYDATA_SUBSCRIPTION_KEY``. The environment
comes from ``MYDATA_ENVIRONMENT``: ``sandbox`` (default) or ``production``.
"""

from __future__ import annotations

import os

from mcp_einvoicing_core.endpoints import EndpointEnvironment, EndpointSet
from mcp_einvoicing_core.http_client import APIKeyConfig, AuthMode, BaseEInvoicingClient

#: The production path carries ``/myDATA``, the sandbox path does not.
ENDPOINTS = EndpointSet(
    sandbox="https://mydataapidev.aade.gr",
    production="https://mydatapi.aade.gr/myDATA",
)


class MissingCredentialsError(ValueError):
    """AADE credentials are not configured."""


def environment() -> EndpointEnvironment:
    """Return the configured environment.

    Raises:
        ValueError: If ``MYDATA_ENVIRONMENT`` is neither ``sandbox`` nor ``production``.
    """
    name = os.getenv("MYDATA_ENVIRONMENT", "sandbox").strip().lower() or "sandbox"
    if name not in ("sandbox", "production"):
        raise ValueError("MYDATA_ENVIRONMENT must be 'sandbox' or 'production'")
    return EndpointEnvironment(name)


class MyDataClient(BaseEInvoicingClient):
    """One AADE account. ``retry`` must stay False for submissions.

    Sending an identical document again through the ERP API cancels the earlier one, so a
    submission is never repeated automatically.
    """

    def __init__(self, user_id: str, subscription_key: str, *, retry: bool = False) -> None:
        super().__init__(
            ENDPOINTS.resolve(environment()),
            auth_mode=AuthMode.API_KEY,
            api_key_config=APIKeyConfig(
                key=subscription_key, header_name="ocp-apim-subscription-key"
            ),
            max_retries=3 if retry else 0,
        )
        self._user_id = user_id

    @classmethod
    def from_env(cls, *, retry: bool = False) -> MyDataClient:
        user_id = os.getenv("MYDATA_USER_ID", "")
        key = os.getenv("MYDATA_SUBSCRIPTION_KEY", "")
        if not user_id or not key:
            raise MissingCredentialsError(
                "Set MYDATA_USER_ID and MYDATA_SUBSCRIPTION_KEY to call AADE."
            )
        return cls(user_id, key, retry=retry)

    async def _get_headers(self) -> dict[str, str]:
        headers = await super()._get_headers()
        headers["Accept"] = "application/xml"
        headers["aade-user-id"] = self._user_id
        return headers

    async def get_xml(self, method: str, params: dict[str, str]) -> bytes:
        response = await self.request("GET", f"/{method}", params=params)
        return response.content

    async def post_xml(
        self, method: str, body: bytes | None = None, params: dict[str, str] | None = None
    ) -> bytes:
        response = await self.request(
            "POST",
            f"/{method}",
            params=params,
            content=body,
            headers={"Content-Type": "application/xml"} if body is not None else None,
            retry_on_401=False,
        )
        return response.content
