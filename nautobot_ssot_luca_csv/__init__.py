"""App declaration for nautobot_ssot_luca_csv."""

# Metadata is inherited from Nautobot. If not including Nautobot in the environment, this should be added
from importlib import metadata

from nautobot.apps import NautobotAppConfig

__version__ = metadata.version(__name__)


class NautobotSsotLucaCsvConfig(NautobotAppConfig):
    """App configuration for the nautobot_ssot_luca_csv app."""

    name = "nautobot_ssot_luca_csv"
    verbose_name = "Nautobot Ssot Luca Csv"
    version = __version__
    author = "NVIDIA"
    description = "Nautobot Ssot Luca Csv."
    base_url = "ssot-luca-csv"
    required_settings = []
    default_settings = {}
    docs_view_name = "plugins:nautobot_ssot_luca_csv:docs"
    searchable_models = ["lucacsv"]


config = NautobotSsotLucaCsvConfig  # pylint:disable=invalid-name
