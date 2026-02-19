"""Diffsync adapters for nautobot_ssot_luca_csv."""

from diffsync import Adapter
from diffsync.exceptions import ObjectAlreadyExists
from nautobot_ssot.contrib import NautobotAdapter

from nautobot_ssot_luca_csv.diffsync import constants as adapter_constants
from nautobot_ssot_luca_csv.diffsync.mixins import (
    ArchiveParsingMixin,
    DeviceMappingMixin,
    P2PMappingMixin,
    PrefixMappingMixin,
)
from nautobot_ssot_luca_csv.diffsync.models import (
    CableSSoTModel,
    ChildDeviceSSoTModel,
    DeviceSSoTModel,
    InterfaceSSoTModel,
    PrefixSSoTModel,
    TargetChildDeviceSSoTModel,
)


class LucaCsvRemoteAdapter(ArchiveParsingMixin, DeviceMappingMixin, P2PMappingMixin, PrefixMappingMixin, Adapter):
    """DiffSync adapter for Luca CSV."""

    device = DeviceSSoTModel
    child_device = ChildDeviceSSoTModel
    interface = InterfaceSSoTModel
    cable = CableSSoTModel
    prefix = PrefixSSoTModel

    top_level = ["device", "child_device", "prefix", "interface", "cable"]

    def __init__(self, *args, job=None, sync=None, client=None, archive_file=None, **kwargs):
        """Initialize Luca CSV."""
        super().__init__(*args, **kwargs)
        self.job = job
        self.sync = sync
        self.conn = client
        self.archive_file = archive_file

    def add(self, obj):
        """Add model to adapter; tolerate duplicate prefix identities."""
        if getattr(obj, "_modelname", None) == "prefix":
            obj_uid = obj.get_unique_id()
            for existing_prefix in self.get_all("prefix"):
                if existing_prefix.get_unique_id() == obj_uid:
                    if self.job:
                        self.job.logger.warning(
                            "Ignoring duplicate prefix identity during source load: %s",
                            obj_uid,
                        )
                    return existing_prefix
        try:
            return super().add(obj)
        except ObjectAlreadyExists:
            if getattr(obj, "_modelname", None) != "prefix":
                raise
            if self.job:
                self.job.logger.warning(
                    "Ignoring duplicate prefix identity during source load: %s",
                    obj.get_unique_id(),
                )
            return obj

    def _get_parent_ingested_device_names(self, loaded_device_models: dict[str, DeviceSSoTModel]) -> set[str]:
        """Return source parent names that are expected to be ingested in Nautobot."""
        if not loaded_device_models:
            return set()

        if self.job and getattr(self.job, "create_missing_devices", False):
            return set(loaded_device_models.keys())

        source_serials = {device_model.serial for device_model in loaded_device_models.values() if device_model.serial}
        if not source_serials:
            return set()

        try:
            from nautobot.dcim.models import Device  # pylint: disable=import-outside-toplevel
        except Exception:  # pragma: no cover - only relevant outside Nautobot runtime.
            if self.job:
                self.job.logger.warning(
                    "Unable to import Device model to derive parent-ingested set; child-device creation will be skipped."
                )
            return set()

        existing_target_serials = set(
            Device.objects.filter(
                serial__in=source_serials,
                tenant__name=adapter_constants.DEFAULT_TENANT,
            ).values_list("serial", flat=True)
        )
        parent_ingested_device_names = {
            device_model.name
            for device_model in loaded_device_models.values()
            if device_model.serial in existing_target_serials
        }
        if self.job:
            self.job.logger.info(
                "Derived %s parent devices eligible for child ingest.",
                len(parent_ingested_device_names),
            )
        return parent_ingested_device_names

    @staticmethod
    def _parent_chassis_model_name(model_name: str | None) -> str | None:
        """Return parent-column chassis model name, appending suffix when needed."""
        if not isinstance(model_name, str):
            return model_name
        normalized = model_name.strip()
        if not normalized:
            return normalized
        if normalized.lower().endswith(" chassis"):
            return normalized
        return f"{normalized} Chassis"

    def _get_parent_column_device_hostnames(self, normalized_links: list[dict]) -> set[str]:
        """Collect hostnames referenced as A_PARENT_DEVICE in normalized P2P rows."""
        parent_device_names: set[str] = set()
        for normalized_link in normalized_links:
            parent_device_name = self._normalize_nullable_text(normalized_link.get("a_parent_device_name"))
            if parent_device_name:
                parent_device_names.add(parent_device_name)
        return parent_device_names

    def load(self):
        """Load data from Luca CSV into SSoT models."""
        archive_bytes = self._read_archive_bytes()
        csv_members = self._read_csv_members_from_archive(archive_bytes)
        parsed_p2p = self._parse_p2p_members(csv_members)
        parent_column_device_hostnames = self._get_parent_column_device_hostnames(parsed_p2p["normalized_links"])

        device_member, device_sheet = self._get_member_by_basename(csv_members, adapter_constants.DEVICE_CSV_NAME)
        self._validate_required_columns(
            member_name=device_member,
            available_headers=device_sheet["headers"],
            required_headers=adapter_constants.DEVICE_REQUIRED_COLUMNS,
        )

        loaded = 0
        skipped = 0
        loaded_device_names: set[str] = set()
        loaded_device_roles: dict[str, str] = {}
        loaded_device_mgmt_macs: dict[str, str] = {}
        loaded_device_models: dict[str, DeviceSSoTModel] = {}
        for row in device_sheet["rows"]:
            model_kwargs = self._map_device_row(row)
            if model_kwargs is None:
                skipped += 1
                continue
            if model_kwargs["name"] in parent_column_device_hostnames:
                model_kwargs["device_type__model"] = self._parent_chassis_model_name(model_kwargs["device_type__model"])
            device_model = DeviceSSoTModel(**model_kwargs)
            self.add(device_model)
            loaded_device_names.add(device_model.name)
            loaded_device_roles[device_model.name] = device_model.role__name
            loaded_device_mgmt_macs[device_model.name] = self._normalize_device_locations_mac(row.get("MAC Address"))
            loaded_device_models[device_model.name] = device_model
            loaded += 1

        if self.job:
            self.job.logger.info("Loaded %s device records from '%s'.", loaded, adapter_constants.DEVICE_CSV_NAME)
            if skipped:
                self.job.logger.warning("Skipped %s device rows due to missing required values.", skipped)

        parent_ingested_device_names = self._get_parent_ingested_device_names(loaded_device_models)
        loaded_child_devices = self._load_child_devices_from_links(
            normalized_links=parsed_p2p["normalized_links"],
            loaded_device_names=loaded_device_names,
            loaded_device_roles=loaded_device_roles,
            loaded_device_models=loaded_device_models,
            parent_ingested_device_names=parent_ingested_device_names,
        )
        loaded_interfaces = self._load_interfaces_from_links(
            normalized_links=parsed_p2p["normalized_links"],
            loaded_device_names=loaded_device_names,
            loaded_device_roles=loaded_device_roles,
            loaded_device_mgmt_macs=loaded_device_mgmt_macs,
        )
        loaded_interface_keys = {(interface.device__name, interface.name) for interface in self.get_all("interface")}
        loaded_cables = self._load_cables_from_links(
            normalized_links=parsed_p2p["normalized_links"],
            loaded_device_names=loaded_device_names,
            loaded_interface_keys=loaded_interface_keys,
        )

        prefix_member, prefix_sheet = self._get_member_by_basename(
            csv_members, adapter_constants.PREFIX_ASSIGNMENTS_CSV_NAME
        )
        self._validate_required_columns(
            member_name=prefix_member,
            available_headers=prefix_sheet["headers"],
            required_headers=adapter_constants.PREFIX_REQUIRED_COLUMNS,
        )
        normalized_prefix_rows, skipped_invalid_prefix_rows = self._normalize_prefix_rows(prefix_sheet["rows"])
        loaded_prefixes, skipped_missing_dependencies = self._load_prefixes(normalized_prefix_rows)

        if self.job:
            self.job.logger.info(
                (
                    "Validated %s P2P CSV files (%s normalized links). "
                    "Loaded %s child devices, %s interfaces, %s cables, and %s prefixes."
                ),
                parsed_p2p["file_count"],
                parsed_p2p["link_count"],
                loaded_child_devices,
                loaded_interfaces,
                loaded_cables,
                loaded_prefixes,
            )
            if skipped_invalid_prefix_rows:
                self.job.logger.warning(
                    "Skipped %s prefix rows due to invalid prefix/VLAN format.",
                    skipped_invalid_prefix_rows,
                )
            if skipped_missing_dependencies:
                self.job.logger.warning(
                    "Skipped %s prefix rows due to missing namespace/VLAN/VRF dependencies in Nautobot.",
                    skipped_missing_dependencies,
                )


class LucaCsvNautobotAdapter(NautobotAdapter):
    """DiffSync adapter for Nautobot."""

    device = DeviceSSoTModel
    child_device = TargetChildDeviceSSoTModel
    interface = InterfaceSSoTModel
    cable = CableSSoTModel
    prefix = PrefixSSoTModel

    top_level = ["device", "child_device", "prefix", "interface", "cable"]
