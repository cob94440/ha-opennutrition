"""Sensors for openNutrition."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfMass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_PROFILE_NAME, DOMAIN
from .coordinator import OpenNutritionCoordinator


@dataclass(frozen=True, kw_only=True)
class OpenNutritionSensorDescription(SensorEntityDescription):
    """Describe an openNutrition sensor."""

    value_fn: Callable[[dict[str, Any]], Any]
    attrs_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None


SENSORS: tuple[OpenNutritionSensorDescription, ...] = (
    OpenNutritionSensorDescription(
        key="energy_today",
        name="Calories aujourd'hui",
        native_unit_of_measurement="kcal",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fire",
        value_fn=lambda d: d.get("energy"),
        attrs_fn=lambda d: {
            "objectif_kcal": d.get("target_kcal"),
            "restantes_kcal": d.get("remaining_kcal"),
            "pourcentage_objectif": d.get("pct_kcal"),
            "journee_complete": d.get("today_complete"),
        },
    ),
    OpenNutritionSensorDescription(
        key="energy_target",
        name="Objectif calories",
        native_unit_of_measurement="kcal",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:target",
        value_fn=lambda d: d.get("target_kcal"),
    ),
    OpenNutritionSensorDescription(
        key="energy_remaining",
        name="Calories restantes",
        native_unit_of_measurement="kcal",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:scale-balance",
        value_fn=lambda d: d.get("remaining_kcal"),
    ),
    OpenNutritionSensorDescription(
        key="protein_today",
        name="Protéines aujourd'hui",
        native_unit_of_measurement="g",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:food-steak",
        value_fn=lambda d: d.get("protein"),
        attrs_fn=lambda d: {
            "objectif_g": d.get("target_protein"),
            "pourcentage_objectif": d.get("pct_protein"),
            "repas_proteines": d.get("protein_meals"),
        },
    ),
    OpenNutritionSensorDescription(
        key="protein_target",
        name="Objectif protéines",
        native_unit_of_measurement="g",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:arm-flex",
        value_fn=lambda d: d.get("target_protein"),
    ),
    OpenNutritionSensorDescription(
        key="carbs_today",
        name="Glucides aujourd'hui",
        native_unit_of_measurement="g",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:bread-slice",
        value_fn=lambda d: d.get("carbohydrate"),
    ),
    OpenNutritionSensorDescription(
        key="fat_today",
        name="Lipides aujourd'hui",
        native_unit_of_measurement="g",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:peanut",
        value_fn=lambda d: d.get("fat"),
    ),
    OpenNutritionSensorDescription(
        key="protein_meals_today",
        name="Repas protéinés aujourd'hui",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:silverware-fork-knife",
        value_fn=lambda d: d.get("protein_meals"),
    ),
    OpenNutritionSensorDescription(
        key="avg_kcal_7d",
        name="Moyenne calories (7j)",
        native_unit_of_measurement="kcal",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:chart-line",
        value_fn=lambda d: d.get("avg_kcal_7d"),
        attrs_fn=lambda d: {"jours_renseignes": d.get("days_logged_7d")},
    ),
    OpenNutritionSensorDescription(
        key="avg_protein_7d",
        name="Moyenne protéines (7j)",
        native_unit_of_measurement="g",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:chart-areaspline",
        value_fn=lambda d: d.get("avg_protein_7d"),
    ),
    OpenNutritionSensorDescription(
        key="body_weight",
        name="Poids",
        device_class=SensorDeviceClass.WEIGHT,
        native_unit_of_measurement=UnitOfMass.KILOGRAMS,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:scale-bathroom",
        value_fn=lambda d: d.get("weight_kg"),
        attrs_fn=lambda d: {"date": d.get("weight_date")},
    ),
    OpenNutritionSensorDescription(
        key="fasting_state",
        name="Jeûne",
        icon="mdi:timer-sand",
        value_fn=lambda d: d.get("fasting_state"),
        attrs_fn=lambda d: {
            "objectif_heures": d.get("fasting_goal_hours"),
            "debut": d.get("fasting_started_at"),
            "heures_ecoulees": d.get("fasting_elapsed_hours"),
            "fenetre": d.get("fasting_window"),
        },
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up openNutrition sensors."""
    coordinator: OpenNutritionCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        OpenNutritionSensor(coordinator, entry, desc) for desc in SENSORS
    )


class OpenNutritionSensor(CoordinatorEntity[OpenNutritionCoordinator], SensorEntity):
    """Representation of an openNutrition sensor."""

    entity_description: OpenNutritionSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: OpenNutritionCoordinator,
        entry: ConfigEntry,
        description: OpenNutritionSensorDescription,
    ) -> None:
        """Initialize the sensor."""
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
    def native_value(self) -> Any:
        """Return the sensor value."""
        if not self.coordinator.data:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra attributes."""
        if not self.coordinator.data or not self.entity_description.attrs_fn:
            return None
        return self.entity_description.attrs_fn(self.coordinator.data)
