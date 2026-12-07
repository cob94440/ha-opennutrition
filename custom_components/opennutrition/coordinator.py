"""DataUpdateCoordinator for openNutrition."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
from typing import Any

from aiohttp import ClientError

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import CONF_BASE_URL, CONF_TOKEN, DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class OpenNutritionCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetch daily nutrition summary from openNutrition."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=DEFAULT_SCAN_INTERVAL,
        )
        self.entry = entry
        self.base_url = entry.data[CONF_BASE_URL].rstrip("/")
        self.token = entry.data[CONF_TOKEN]

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch the last 7 days summary from /api/v1/integration/summary."""
        today = dt_util.now().date()
        date_from = (today - timedelta(days=6)).isoformat()
        date_to = today.isoformat()
        url = f"{self.base_url}/api/v1/integration/summary?from={date_from}&to={date_to}"

        session = async_get_clientsession(self.hass)
        headers = {"Authorization": f"Bearer {self.token}"}

        try:
            async with session.get(url, headers=headers, timeout=15) as resp:
                if resp.status in (401, 403):
                    raise ConfigEntryAuthFailed("Token openNutrition invalide ou révoqué")
                if resp.status != 200:
                    text = await resp.text()
                    raise UpdateFailed(f"HTTP {resp.status}: {text[:200]}")
                payload = await resp.json()
        except ConfigEntryAuthFailed:
            raise
        except (ClientError, TimeoutError) as err:
            raise UpdateFailed(f"Erreur de connexion à openNutrition: {err}") from err

        return self._parse_summary(payload, date_to)

    @staticmethod
    def _parse_summary(payload: dict[str, Any], today_str: str) -> dict[str, Any]:
        """Normalize summary.v1 payload for sensors."""
        days: list[dict[str, Any]] = payload.get("days") or []
        today_data = next((d for d in days if d.get("date") == today_str), None)

        # Fallback targets from most recent logged day if today isn't logged yet
        latest_day = days[-1] if days else None
        targets_src = (today_data or latest_day or {}).get("targets") or {}
        target_kcal = targets_src.get("energy")
        target_protein = targets_src.get("protein")

        energy = float(today_data["energy"]) if today_data and today_data.get("energy") is not None else 0.0
        protein = float(today_data["protein"]) if today_data and today_data.get("protein") is not None else 0.0
        carbs = float(today_data["carbohydrate"]) if today_data and today_data.get("carbohydrate") is not None else 0.0
        fat = float(today_data["fat"]) if today_data and today_data.get("fat") is not None else 0.0
        protein_meals = int(today_data["proteinMeals"]) if today_data and today_data.get("proteinMeals") is not None else 0
        complete = bool(today_data.get("complete")) if today_data else False

        # 7-day averages over logged days
        logged_energies = [float(d["energy"]) for d in days if d.get("energy") is not None]
        logged_proteins = [float(d["protein"]) for d in days if d.get("protein") is not None]
        avg_kcal_7d = round(sum(logged_energies) / len(logged_energies), 0) if logged_energies else 0.0
        avg_protein_7d = round(sum(logged_proteins) / len(logged_proteins), 1) if logged_proteins else 0.0

        # Latest body weight
        weights = payload.get("bodyWeights") or []
        latest_weight = weights[-1] if weights else None
        weight_kg = None
        weight_date = None
        if latest_weight:
            raw_w = latest_weight.get("weightKg", latest_weight.get("kg"))
            weight_kg = round(float(raw_w), 2) if raw_w is not None else None
            weight_date = latest_weight.get("date")

        # Fasting state
        fasting = payload.get("fasting") or {}
        fasting_enabled = bool(fasting.get("enabled"))
        fasting_started = fasting.get("startedAt")
        fasting_goal = fasting.get("goalHours")
        fasting_active = bool(fasting_enabled and fasting_started)
        fasting_elapsed_h = None
        if fasting_active and fasting_started:
            try:
                started_dt = datetime.fromisoformat(fasting_started.replace("Z", "+00:00"))
                fasting_elapsed_h = round((dt_util.utcnow() - started_dt).total_seconds() / 3600, 1)
            except ValueError:
                fasting_elapsed_h = None

        if not fasting_enabled:
            fasting_state = "Désactivé"
        elif fasting_active:
            fasting_state = "En jeûne"
        else:
            fasting_state = "Fenêtre alimentaire"

        remaining_kcal = round(float(target_kcal) - energy, 0) if target_kcal is not None else None
        pct_kcal = round((energy / float(target_kcal)) * 100, 1) if target_kcal else None
        pct_protein = round((protein / float(target_protein)) * 100, 1) if target_protein else None

        return {
            "today_logged": today_data is not None,
            "today_complete": complete,
            "energy": round(energy, 0),
            "target_kcal": round(float(target_kcal), 0) if target_kcal is not None else None,
            "remaining_kcal": remaining_kcal,
            "pct_kcal": pct_kcal,
            "protein": round(protein, 1),
            "target_protein": round(float(target_protein), 1) if target_protein is not None else None,
            "pct_protein": pct_protein,
            "carbohydrate": round(carbs, 1),
            "fat": round(fat, 1),
            "protein_meals": protein_meals,
            "avg_kcal_7d": avg_kcal_7d,
            "avg_protein_7d": avg_protein_7d,
            "days_logged_7d": len(days),
            "weight_kg": weight_kg,
            "weight_date": weight_date,
            "fasting_enabled": fasting_enabled,
            "fasting_active": fasting_active,
            "fasting_state": fasting_state,
            "fasting_goal_hours": fasting_goal,
            "fasting_started_at": fasting_started,
            "fasting_elapsed_hours": fasting_elapsed_h,
            "fasting_window": fasting.get("window"),
            "subject_id": (payload.get("subject") or {}).get("id"),
        }
