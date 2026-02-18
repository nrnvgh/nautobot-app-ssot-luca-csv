"""Device mapping helpers for Luca CSV adapters."""

from nautobot_ssot_luca_csv.diffsync import constants as adapter_constants


class DeviceMappingMixin:
    """Shared device row mapping methods."""

    @staticmethod
    def _parse_position(value: str | None) -> int | None:
        """Parse rack position value from CSV."""
        if value is None:
            return None
        normalized = str(value).strip()
        if not normalized:
            return None
        try:
            return int(normalized)
        except ValueError:
            return None

    def _map_device_row(self, row: dict) -> dict | None:
        """Map one normalized CSV row into DeviceSSoTModel kwargs."""
        serial = row.get("Serial Number")
        name = row.get("Hostname")
        manufacturer_name = row.get("Make")
        if not serial or not name:
            return None
        if not manufacturer_name:
            return None
        if not row.get("Role"):
            return None
        if not (row.get("Room") and row.get("Rack") and row.get("Position")):
            return None

        model_data = {
            "serial": serial,
            "name": name,
            "status__name": adapter_constants.DEVICE_STATUS_TO_USE_AFTER_UPDATE,
            "role__name": row.get("Role"),
            "device_type__model": row.get("Model"),
            "device_type__manufacturer__name": manufacturer_name,
            "tenant__name": adapter_constants.DEFAULT_TENANT,
            # Device placement comes from the "Room" column (renamed to Module in some environments).
            "location__name": row.get("Room"),
            "rack__name": row.get("Rack"),
            "rack__location__name": row.get("Room"),
            "position": self._parse_position(row.get("Position")),
            "face": adapter_constants.DEVICE_RACK_FACE_DEFAULT,
            "example_custom_field": None,
        }
        return model_data
