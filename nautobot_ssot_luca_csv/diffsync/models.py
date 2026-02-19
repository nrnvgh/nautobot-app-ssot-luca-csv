"""Diffsync models for nautobot_ssot_luca_csv."""
import ipaddress
from typing import Annotated

from nautobot.dcim.models import Cable, Device, Interface
from nautobot.ipam.models import Prefix
from nautobot_ssot.contrib import CustomFieldAnnotation, NautobotModel
from pydantic import Field, field_validator, model_validator


class DeviceSSoTModel(NautobotModel):
    """SSoT model for Luca CSV devices."""

    _model = Device
    _modelname = "device"
    _identifiers = ("serial",)
    _attributes = (
        "name",
        "status__name",
        "role__name",
        "device_type__model",
        "device_type__manufacturer__name",
        "tenant__name",
        "location__name",
        "rack__name",
        "rack__location__name",
        "position",
        "face",
        "example_custom_field",
    )

    serial: str
    name: str
    status__name: str | None = None
    role__name: str
    device_type__model: str | None = None
    device_type__manufacturer__name: str | None = None
    tenant__name: str | None = None
    location__name: str | None = None
    rack__name: str | None = None
    rack__location__name: str | None = None
    position: int | None = None
    face: str | None = None
    ip_address: str | None = None
    example_custom_field: Annotated[str | None, CustomFieldAnnotation(key="my_example_custom_field")] = None

    def update(self, attrs):
        """Update a device, warning when rack placement constraints fail."""
        try:
            return super().update(attrs)
        except Exception as exc:
            error_text = str(exc)
            placement_error_detected = (
                "position" in error_text.lower()
                and (
                    "does not have sufficient space" in error_text.lower()
                    or "occupied" in error_text.lower()
                    or "doesn't exist" in error_text.lower()
                )
            )
            if placement_error_detected:
                try:
                    job_logger = getattr(getattr(getattr(self, "adapter", None), "job", None), "logger", None)
                    if job_logger is not None:
                        job_logger.warning(
                            (
                                "Device placement update failed for serial=%s name=%s rack=%s position=%s face=%s; "
                                "rack position is not available/valid: %s"
                            ),
                            getattr(self, "serial", None),
                            attrs.get("name", getattr(self, "name", None)),
                            getattr(self, "rack__name", None),
                            attrs.get("position"),
                            attrs.get("face"),
                            error_text,
                        )
                except Exception:
                    pass
            should_retry_without_placement = (
                "U" in error_text
                and "occupied" in error_text
                and "position" in error_text
                and ("position" in attrs or "face" in attrs)
            )
            if should_retry_without_placement:
                retry_attrs = {key: value for key, value in attrs.items() if key not in {"position", "face"}}
                return super().update(retry_attrs)
            raise


class ChildDeviceSSoTModel(DeviceSSoTModel):
    """SSoT model for LUCA-derived child devices."""

    _modelname = "child_device"
    _attributes = (
        *DeviceSSoTModel._attributes,
        "parent_bay__device__name",
        "parent_bay__name",
    )
    parent_bay__device__name: str | None = None
    parent_bay__name: str | None = None

    @classmethod
    def create(cls, adapter, ids, attrs):
        """Create a child device."""
        return super().create(adapter, ids, attrs)


class TargetChildDeviceSSoTModel(DeviceSSoTModel):
    """Target-side child model; handles bay assignment without parent_bay lookups during load."""

    _modelname = "child_device"

    @classmethod
    def create(cls, adapter, ids, attrs):
        """Create child device, then assign it into parent device bay if provided."""
        bay_parent_device_name = attrs.pop("parent_bay__device__name", None)
        bay_name = attrs.pop("parent_bay__name", None)
        result = super().create(adapter, ids, attrs)

        if not bay_parent_device_name or not bay_name:
            return result

        try:
            from nautobot.dcim.models import DeviceBay  # pylint: disable=import-outside-toplevel

            created_serial = ids.get("serial")
            if not created_serial:
                return result
            created_device = Device.objects.get(serial=created_serial)
            parent_device = Device.objects.filter(name=bay_parent_device_name).first()
            if parent_device is None:
                return result

            parent_bay = DeviceBay.objects.filter(device=parent_device, name=str(bay_name)).first()
            if parent_bay is None:
                parent_bay = DeviceBay(device=parent_device, name=str(bay_name), label="")
                parent_bay.validated_save()

            parent_bay.installed_device = created_device
            parent_bay.validated_save()
        except Exception:
            raise
        return result


class InterfaceSSoTModel(NautobotModel):
    """SSoT model for Luca CSV interfaces."""

    _model = Interface
    _modelname = "interface"
    _identifiers = ("device__name", "name")
    _attributes = (
        "description",
        "enabled",
        "label",
        "mac_address",
        "mgmt_only",
        "mtu",
        "role__name",
        "speed",
        "status__name",
        "type",
    )

    device__name: str
    name: str
    description: str | None = None
    enabled: bool = True
    label: str = ""
    mac_address: str | None = None
    mgmt_only: bool = False
    mtu: int | None = None
    role__name: str | None = None
    speed: int | None = None
    status__name: str | None = None
    type: str | None = None

    @field_validator("mac_address", mode="before")
    @classmethod
    def _normalize_mac_address(cls, value: object) -> str | None:
        """Normalize MAC values from CSV strings and Nautobot EUI objects."""
        if value is None:
            return None
        normalized = str(value).strip()
        if not normalized:
            return None
        compact = normalized.replace("-", "").replace(":", "").replace(".", "").lower()
        if len(compact) == 12 and all(character in "0123456789abcdef" for character in compact):
            return ":".join(compact[index : index + 2] for index in range(0, 12, 2))
        return normalized.lower()


class CableSSoTModel(NautobotModel):
    """SSoT model for Luca CSV cables."""

    _model = Cable
    _modelname = "cable"
    _identifiers = (
        "termination_a__device__name",
        "termination_a__name",
        "termination_a__app_label",
        "termination_a__model",
        "termination_b__device__name",
        "termination_b__name",
        "termination_b__app_label",
        "termination_b__model",
    )
    _attributes = (
        "status__name",
        "type",
    )

    termination_a__device__name: str
    termination_a__name: str
    termination_a__app_label: str
    termination_a__model: str
    termination_b__device__name: str
    termination_b__name: str
    termination_b__app_label: str
    termination_b__model: str
    status__name: str
    type: str


class PrefixSSoTModel(NautobotModel):
    """SSoT model for Luca CSV prefixes."""

    _model = Prefix
    _modelname = "prefix"
    _identifiers = (
        "network",
        "prefix_length",
        "namespace__name",
    )
    _attributes = (
        "role__name",
        "status__name",
        "type",
        "vlan__vid",
        "vrfs",
    )

    network: ipaddress.IPv4Network | ipaddress.IPv6Network | str
    prefix_length: int
    namespace__name: str
    role__name: str | None = None
    status__name: str
    type: str
    vlan__vid: int | None = None
    vrfs: list[dict[str, str]] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _populate_network_fields_from_prefix(cls, data: object) -> object:
        """Backwards-compatible support for legacy 'prefix' payloads."""
        if not isinstance(data, dict):
            return data
        populated = dict(data)

        if populated.get("vrf__name"):
            populated.setdefault("vrfs", [{"name": str(populated["vrf__name"])}])
            populated.pop("vrf__name", None)
        else:
            populated.setdefault("vrfs", [])

        if populated.get("network") is not None and populated.get("prefix_length") is not None:
            return populated

        prefix = populated.get("prefix")
        if not prefix:
            return populated

        network = ipaddress.ip_network(str(prefix), strict=False)
        populated.setdefault("network", str(network.network_address))
        populated.setdefault("prefix_length", network.prefixlen)
        return populated
