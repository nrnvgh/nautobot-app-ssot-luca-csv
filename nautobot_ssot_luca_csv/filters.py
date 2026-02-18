"""Filtering for nautobot_ssot_luca_csv."""

from nautobot.apps.filters import NameSearchFilterSet, NautobotFilterSet

from nautobot_ssot_luca_csv import models


class LucaCSVFilterSet(NameSearchFilterSet, NautobotFilterSet):  # pylint: disable=too-many-ancestors
    """Filter for LucaCSV."""

    class Meta:
        """Meta attributes for filter."""

        model = models.LucaCSV

        # add any fields from the model that you would like to filter your searches by using those
        fields = "__all__"
