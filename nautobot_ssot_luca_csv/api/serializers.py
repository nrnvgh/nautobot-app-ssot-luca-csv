"""API serializers for nautobot_ssot_luca_csv."""

from nautobot.apps.api import NautobotModelSerializer, TaggedModelSerializerMixin

from nautobot_ssot_luca_csv import models


class LucaCSVSerializer(NautobotModelSerializer, TaggedModelSerializerMixin):  # pylint: disable=too-many-ancestors
    """LucaCSV Serializer."""

    class Meta:
        """Meta attributes."""

        model = models.LucaCSV
        fields = "__all__"

        # Option for disabling write for certain fields:
        # read_only_fields = []
