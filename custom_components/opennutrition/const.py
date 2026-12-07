"""Constants for the openNutrition integration."""

from datetime import timedelta

DOMAIN = "opennutrition"
PLATFORMS = ["sensor", "binary_sensor"]

CONF_BASE_URL = "base_url"
CONF_TOKEN = "token"
CONF_PROFILE_NAME = "profile_name"
CONF_CREDENTIAL = "credential"

DEFAULT_BASE_URL = "https://opennutrition.myelinenet.ovh"
DEFAULT_SCAN_INTERVAL = timedelta(minutes=5)
