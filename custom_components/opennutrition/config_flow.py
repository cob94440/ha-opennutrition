"""Config flow for openNutrition."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from aiohttp import ClientError
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .const import (
    CONF_BASE_URL,
    CONF_CREDENTIAL,
    CONF_PROFILE_NAME,
    CONF_TOKEN,
    DEFAULT_BASE_URL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class OpenNutritionConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for openNutrition."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            profile_name = user_input[CONF_PROFILE_NAME].strip()
            base_url = user_input[CONF_BASE_URL].strip().rstrip("/")
            credential = user_input[CONF_CREDENTIAL].strip()
            session = async_get_clientsession(self.hass)

            token = credential
            # If user provided an 8-char pairing code (not starting with on_), redeem it first
            if not credential.startswith("on_"):
                try:
                    async with session.post(
                        f"{base_url}/api/v1/integration/pair/redeem",
                        json={"code": credential, "app": "Home Assistant"},
                        timeout=15,
                    ) as resp:
                        if resp.status == 401:
                            errors["base"] = "invalid_auth"
                        elif resp.status != 200:
                            errors["base"] = "cannot_connect"
                        else:
                            data = await resp.json()
                            token = data.get("token", "")
                            if not token:
                                errors["base"] = "invalid_auth"
                except (ClientError, TimeoutError):
                    errors["base"] = "cannot_connect"

            if not errors:
                today = dt_util.now().date()
                date_from = (today - timedelta(days=1)).isoformat()
                date_to = today.isoformat()
                try:
                    async with session.get(
                        f"{base_url}/api/v1/integration/summary?from={date_from}&to={date_to}",
                        headers={"Authorization": f"Bearer {token}"},
                        timeout=15,
                    ) as resp:
                        if resp.status in (401, 403):
                            errors["base"] = "invalid_auth"
                        elif resp.status != 200:
                            errors["base"] = "cannot_connect"
                        else:
                            payload = await resp.json()
                            subject_id = (payload.get("subject") or {}).get("id") or profile_name.lower()
                            await self.async_set_unique_id(f"{base_url}_{subject_id}")
                            self._abort_if_unique_id_configured()
                            return self.async_create_entry(
                                title=f"openNutrition ({profile_name})",
                                data={
                                    CONF_PROFILE_NAME: profile_name,
                                    CONF_BASE_URL: base_url,
                                    CONF_TOKEN: token,
                                },
                            )
                except (ClientError, TimeoutError):
                    errors["base"] = "cannot_connect"

        schema = vol.Schema(
            {
                vol.Required(CONF_PROFILE_NAME, default="Chris"): str,
                vol.Required(CONF_BASE_URL, default=DEFAULT_BASE_URL): str,
                vol.Required(CONF_CREDENTIAL): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
