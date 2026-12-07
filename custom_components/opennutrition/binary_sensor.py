"""Binary sensors for openNutrition."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_PROFILE_NAME, DOMAIN
from .coordinator import OpenNutritionCoordinator


@dataclass(frozen=True, kw_only=True)
class OpenNutritionBinarySensorDescription(BinarySensorEntityDescription):
    """Describe an openNutrition binary sensor."""

    value_fn: Callable[[dict[str, Any]], bool]


BINARY_SENSORS: tuple[OpenNutritionBinarySensorDescription, ...] = (
    OpenNutritionBinarySensorDescription(
        key="today_logged",
        name="Journal renseigné aujourd'hui",
        icon="mdi:notebook-check",
        value_fn=lambda d: bool(d.get("today_logged")),
    ),
    OpenNutritionBinarySensorDescription(
        key="fasting_active",
        name="Jeûne en cours",
        icon="mdi:timer-outline",
        value_fn=lambda d: bool(d.get("fasting_active")),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up openNutrition binary sensors."""
    coordinator: OpenNutritionCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        OpenNutritionBinarySensor(coordinator, entry, desc) for desc in BINARY_SENSORS
    )


class OpenNutritionBinarySensor(
    CoordinatorEntity[OpenNutritionCoordinator], BinarySensorEntity
):
    """Representation of an openNutrition binary sensor."""

    entity_description: OpenNutritionBinarySensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: OpenNutritionCoordinator,
        entry: ConfigEntry,
        description: OpenNutritionBinarySensorDescription,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        profile = entry.data[CONF_PROFILE_NAME]
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"openNutrition {profile}",
            manufacturer="openNutrition",
            model="Self-Hosted Nutrition Tracker",
        )

    @property
    def is_on(self) -> bool | None:
        """Return true if the binary sensor is on."""
        if not self.coordinator.data:
            return None
        return self.entity_description.value_fn(self.coordinator.data)
