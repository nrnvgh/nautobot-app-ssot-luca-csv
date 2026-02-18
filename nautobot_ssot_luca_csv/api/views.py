"""API views for nautobot_ssot_luca_csv."""

from nautobot.apps.api import NautobotModelViewSet

from nautobot_ssot_luca_csv import filters, models
from nautobot_ssot_luca_csv.api import serializers


class LucaCSVViewSet(NautobotModelViewSet):  # pylint: disable=too-many-ancestors
    """LucaCSV viewset."""

    queryset = models.LucaCSV.objects.all()
    serializer_class = serializers.LucaCSVSerializer
    filterset_class = filters.LucaCSVFilterSet

    # Option for modifying the default HTTP methods:
    # http_method_names = ["get", "post", "put", "patch", "delete", "head", "options", "trace"]
