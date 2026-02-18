"""Jobs for Luca CSV SSoT integration."""

from diffsync.enum import DiffSyncFlags
from nautobot.apps.jobs import BooleanVar, FileVar, register_jobs
from nautobot_ssot.jobs.base import DataSource

from nautobot_ssot_luca_csv.diff import CustomOrderingDiff
from nautobot_ssot_luca_csv.diffsync import constants as adapter_constants
from nautobot_ssot_luca_csv.diffsync.adapters import LucaCsvNautobotAdapter, LucaCsvRemoteAdapter


class LucaCsvDataSource(DataSource):
    """Luca CSV SSoT Data Source."""

    source_archive = FileVar(description="Upload LUCA source archive (zip, tar, tgz, tar.gz)")
    create_missing_devices = BooleanVar(
        description="Create devices that exist in CSV but not in Nautobot.",
        default=False,
    )
    sync_deletes = BooleanVar(description="Delete Nautobot objects not present in the CSV source.", default=True)
    debug = BooleanVar(description="Enable for more verbose debug logging", default=False)

    class Meta:  # pylint: disable=too-few-public-methods
        """Meta data for Luca CSV."""

        name = "Luca CSV to Nautobot"
        data_source = "Luca CSV"
        data_target = "Nautobot"
        description = "Sync information from Luca CSV to Nautobot"

    @classmethod
    def config_information(cls):
        """Dictionary describing the configuration of this DataSource."""
        return {}

    @classmethod
    def data_mappings(cls):
        """List describing the data mappings involved in this DataSource."""
        return ()

    def load_source_adapter(self):
        """Load data from Luca CSV into DiffSync models."""
        self.source_adapter = LucaCsvRemoteAdapter(job=self, sync=self.sync, archive_file=self.source_archive)
        self.source_adapter.load()

    def load_target_adapter(self):
        """Load data from Nautobot into DiffSync models."""
        self.target_adapter = LucaCsvNautobotAdapter(job=self, sync=self.sync)
        self.target_adapter.load()

    def run(
        self, dryrun, memory_profiling, source_archive, create_missing_devices, sync_deletes, debug, *args, **kwargs
    ):  # pylint: disable=arguments-differ, too-many-arguments
        """Perform data synchronization."""
        self.source_archive = source_archive
        self.create_missing_devices = create_missing_devices
        self.sync_deletes = sync_deletes
        self.debug = debug
        self.dryrun = dryrun
        self.memory_profiling = memory_profiling
        super().run(dryrun=self.dryrun, memory_profiling=self.memory_profiling, *args, **kwargs)

    def execute_sync(self):
        """Method to synchronize the difference from `self.diff`, from SOURCE to TARGET adapter.

        Overridden to use a CustomOrderingDiff diff_class.
        """
        sync_flags = self.diffsync_flags
        if not self.sync_deletes:
            sync_flags = sync_flags | DiffSyncFlags.SKIP_UNMATCHED_DST  # pylint: disable=unsupported-binary-operation

        if self.source_adapter is None or self.target_adapter is None:
            self.logger.warning("One of the adapters was not properly initialized prior to synchronization.")
            return

        # Phase 1: device sync only. Preserve "no device create" behavior.
        original_source_top_level = self.source_adapter.top_level
        original_target_top_level = self.target_adapter.top_level
        try:
            self.source_adapter.top_level = ["device"]
            self.target_adapter.top_level = ["device"]
            device_sync_flags = sync_flags
            if not self.create_missing_devices:
                device_sync_flags = (
                    device_sync_flags | DiffSyncFlags.SKIP_UNMATCHED_SRC  # pylint: disable=unsupported-binary-operation
                )
            # Preserve child lifecycle in later phases; do parent deletes explicitly.
            device_sync_flags = (
                device_sync_flags | DiffSyncFlags.SKIP_UNMATCHED_DST  # pylint: disable=unsupported-binary-operation
            )
            self.source_adapter.sync_to(self.target_adapter, flags=device_sync_flags, diff_class=CustomOrderingDiff)
            self._delete_unmatched_parent_devices()

            # Phase 2: child-device sync only. Never delete via this phase.
            self.target_adapter = LucaCsvNautobotAdapter(job=self, sync=self.sync)
            self.target_adapter.top_level = ["child_device"]
            self.target_adapter.load()
            self.source_adapter.top_level = ["child_device"]
            self.target_adapter.top_level = ["child_device"]
            child_device_sync_flags = sync_flags | DiffSyncFlags.SKIP_UNMATCHED_DST
            self.source_adapter.sync_to(
                self.target_adapter,
                flags=child_device_sync_flags,
                diff_class=CustomOrderingDiff,
            )
            self._assign_child_devices_to_bays()

            # Phase 3: prefix sync only.
            self.target_adapter = LucaCsvNautobotAdapter(job=self, sync=self.sync)
            self.target_adapter.load()
            self.source_adapter.top_level = ["prefix"]
            self.target_adapter.top_level = ["prefix"]
            self.source_adapter.sync_to(self.target_adapter, flags=sync_flags, diff_class=CustomOrderingDiff)

            # Phase 4: interface sync only.
            self.target_adapter = LucaCsvNautobotAdapter(job=self, sync=self.sync)
            self.target_adapter.load()
            self.source_adapter.top_level = ["interface"]
            self.target_adapter.top_level = ["interface"]
            self.source_adapter.sync_to(self.target_adapter, flags=sync_flags, diff_class=CustomOrderingDiff)

            # Phase 5: cable sync only. Interfaces must already exist.
            self.target_adapter = LucaCsvNautobotAdapter(job=self, sync=self.sync)
            self.target_adapter.load()
            self.source_adapter.top_level = ["cable"]
            self.target_adapter.top_level = ["cable"]
            self.source_adapter.sync_to(self.target_adapter, flags=sync_flags, diff_class=CustomOrderingDiff)
        finally:
            self.source_adapter.top_level = original_source_top_level
            self.target_adapter.top_level = original_target_top_level

    def _assign_child_devices_to_bays(self):
        """Assign source child devices into parent bays, including pre-existing children."""
        try:
            from nautobot.dcim.models import Device, DeviceBay  # pylint: disable=import-outside-toplevel
        except Exception:  # pylint: disable=broad-exception-caught
            return

        source_child_devices = list(self.source_adapter.get_all("child_device")) if self.source_adapter else []

        for child in source_child_devices:
            parent_device_name = getattr(child, "parent_bay__device__name", None)
            parent_bay_name = getattr(child, "parent_bay__name", None)
            child_serial = getattr(child, "serial", None)
            child_name = getattr(child, "name", None)
            if not parent_device_name or not parent_bay_name or not child_serial:
                continue

            target_child = Device.objects.filter(serial=child_serial).first()
            if target_child is None:
                if child_name:
                    target_child = Device.objects.filter(name=child_name).first()
                if target_child is None:
                    continue

            parent_device = Device.objects.filter(name=parent_device_name).first()
            if parent_device is None:
                continue

            parent_bay = DeviceBay.objects.filter(device=parent_device, name=str(parent_bay_name)).first()
            if parent_bay is None:
                parent_bay = DeviceBay(device=parent_device, name=str(parent_bay_name), label="")
                try:
                    parent_bay.validated_save()
                except Exception:  # pylint: disable=broad-exception-caught
                    continue

            if parent_bay.installed_device_id == target_child.id:
                continue

            try:
                parent_bay.installed_device = target_child
                parent_bay.validated_save()
            except Exception:  # pylint: disable=broad-exception-caught
                continue

    def _delete_unmatched_parent_devices(self) -> None:
        """Delete unmatched parent devices while preserving child-device lifecycle for later phases."""
        if not self.sync_deletes:
            return

        source_parent_serials = {
            device.serial
            for device in (self.source_adapter.get_all("device") if self.source_adapter else [])
            if getattr(device, "serial", None)
        }
        try:
            from nautobot.dcim.models import Device  # pylint: disable=import-outside-toplevel
        except Exception:  # pylint: disable=broad-exception-caught
            return

        deletion_qs = Device.objects.filter(
            tenant__name=adapter_constants.DEFAULT_TENANT,
            parent_bay__isnull=True,
        ).exclude(serial__in=source_parent_serials)
        for candidate in deletion_qs:
            try:
                candidate.delete()
            except Exception:  # pylint: disable=broad-exception-caught
                continue

jobs = [LucaCsvDataSource]
register_jobs(*jobs)
