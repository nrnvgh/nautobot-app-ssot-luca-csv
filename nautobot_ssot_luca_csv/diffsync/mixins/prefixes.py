"""Prefix normalization and loading helpers for Luca CSV adapters."""

import ipaddress

from diffsync.exceptions import ObjectAlreadyExists
from nautobot.extras.models import Role
from nautobot.ipam.models import Namespace, VLAN, VRF

from nautobot_ssot_luca_csv.diffsync import constants as adapter_constants
from nautobot_ssot_luca_csv.diffsync.models import PrefixSSoTModel


class PrefixMappingMixin:
    """Shared prefix parsing and model-loading methods."""

    def _normalize_prefix_rows(self, rows: list[dict]) -> tuple[list[dict], int]:
        """Normalize Prefix Assignments rows with LUCA-equivalent rules."""
        normalized_prefixes: list[dict] = []
        skipped_invalid = 0

        for row in rows:
            prefix_raw = str(row.get("Prefix") or "").strip()
            role_name = str(row.get("Role") or "").strip()
            if not prefix_raw or not role_name:
                continue

            try:
                prefix_network = ipaddress.ip_network(prefix_raw, strict=False)
            except ValueError:
                skipped_invalid += 1
                continue

            vlan_value = self._normalize_prefix_vlan(row.get("VLAN"))
            if vlan_value == "INVALID":
                skipped_invalid += 1
                continue

            vrf_name = self._normalize_nullable_name(row.get("VRF"))
            namespace_name = self._normalize_nullable_name(row.get("Namespace")) or adapter_constants.DEFAULT_NAMESPACE
            normalized_prefixes.append(
                {
                    "prefix": str(prefix_network),
                    "network": str(prefix_network.network_address),
                    "prefix_length": prefix_network.prefixlen,
                    "role__name": role_name,
                    "namespace__name": namespace_name,
                    "vlan__vid": vlan_value,
                    "vrf__name": vrf_name,
                }
            )

        return normalized_prefixes, skipped_invalid

    @staticmethod
    def _normalize_nullable_name(value: str | None) -> str | None:
        """Normalize nullable textual fields where 'n/a' is empty."""
        if value is None:
            return None
        normalized = str(value).strip()
        if not normalized or normalized.lower() == "n/a":
            return None
        return normalized

    def _normalize_prefix_vlan(self, value: str | None) -> int | None | str:
        """Normalize VLAN from Prefix Assignments; return 'INVALID' for bad values."""
        if value is None:
            return None
        normalized = str(value).strip()
        if not normalized or normalized.lower() == "n/a":
            return None
        vlan_value = self._to_int(normalized)
        if vlan_value is None:
            return "INVALID"
        return vlan_value

    def _load_prefixes(self, normalized_prefix_rows: list[dict]) -> tuple[int, int]:
        """Load prefix models after dependency checks and aggregate prefix handling."""
        loaded_prefixes = 0
        skipped_missing_dependencies = 0
        skipped_duplicate_prefix_rows = 0
        skipped_add_collisions = 0
        skipped_missing_role_dependencies = 0
        skipped_missing_namespace_dependencies = 0
        aggregate_prefixes = self._aggregate_prefixes(normalized_prefix_rows)
        vlan_dependency_cache: dict[int, bool] = {}
        vrf_dependency_cache: dict[str, bool] = {}
        role_dependency_cache: dict[str, bool] = {}
        namespace_dependency_cache: dict[str, bool] = {}
        missing_namespace_names: set[str] = set()
        prefix_models_by_key: dict[tuple[str, int, str], PrefixSSoTModel] = {}

        for row in normalized_prefix_rows:
            vlan_vid = row["vlan__vid"]
            if row["prefix"] in aggregate_prefixes:
                vlan_vid = None

            vrf_name = row["vrf__name"]
            if vlan_vid is not None:
                if vlan_vid not in vlan_dependency_cache:
                    vlan_dependency_cache[vlan_vid] = VLAN.objects.filter(vid=vlan_vid).exists()
                if not vlan_dependency_cache[vlan_vid]:
                    skipped_missing_dependencies += 1
                    continue

            if vrf_name:
                if vrf_name not in vrf_dependency_cache:
                    vrf_dependency_cache[vrf_name] = VRF.objects.filter(name=vrf_name).exists()
                if not vrf_dependency_cache[vrf_name]:
                    skipped_missing_dependencies += 1
                    continue

            role_name = row["role__name"]
            if role_name not in role_dependency_cache:
                role_dependency_cache[role_name] = Role.objects.filter(
                    name=role_name,
                    content_types__app_label="ipam",
                    content_types__model="prefix",
                ).exists()
            if not role_dependency_cache[role_name]:
                skipped_missing_role_dependencies += 1
                continue

            namespace_name = row["namespace__name"]
            if namespace_name not in namespace_dependency_cache:
                namespace_dependency_cache[namespace_name] = Namespace.objects.filter(name=namespace_name).exists()
            if not namespace_dependency_cache[namespace_name]:
                skipped_missing_namespace_dependencies += 1
                if len(missing_namespace_names) < 5:
                    missing_namespace_names.add(namespace_name)
                continue

            key = (row["network"], row["prefix_length"], row["namespace__name"])
            if key in prefix_models_by_key:
                skipped_duplicate_prefix_rows += 1
                existing_model = prefix_models_by_key[key]

                existing_vrfs = existing_model.vrfs or []
                existing_vrf_names = {item.get("name") for item in existing_vrfs if item.get("name")}
                if vrf_name and vrf_name not in existing_vrf_names:
                    existing_model.vrfs = [*existing_vrfs, {"name": vrf_name}]

                # Preserve LUCA aggregate behavior for conflicting duplicate VLAN values.
                if existing_model.vlan__vid != vlan_vid:
                    existing_model.vlan__vid = None
                continue

            prefix_models_by_key[key] = PrefixSSoTModel(
                network=row["network"],
                prefix_length=row["prefix_length"],
                namespace__name=row["namespace__name"],
                role__name=role_name,
                status__name=adapter_constants.PREFIX_STATUS_DEFAULT,
                type=adapter_constants.PREFIX_TYPE_DEFAULT,
                vlan__vid=vlan_vid,
                vrfs=[{"name": vrf_name}] if vrf_name else [],
            )

        for prefix_model in prefix_models_by_key.values():
            try:
                self.add(prefix_model)
                loaded_prefixes += 1
            except ObjectAlreadyExists:
                skipped_add_collisions += 1

        if skipped_duplicate_prefix_rows and getattr(self, "job", None):
            self.job.logger.warning(
                "Collapsed %s duplicate prefix rows by (network, prefix_length, namespace).",
                skipped_duplicate_prefix_rows,
            )
        if skipped_add_collisions and getattr(self, "job", None):
            self.job.logger.warning(
                "Skipped %s prefix rows because that identity was already loaded.",
                skipped_add_collisions,
            )
        if skipped_missing_role_dependencies and getattr(self, "job", None):
            self.job.logger.warning(
                "Skipped %s prefix rows due to missing role dependencies in Nautobot.",
                skipped_missing_role_dependencies,
            )
        if skipped_missing_namespace_dependencies and getattr(self, "job", None):
            self.job.logger.warning(
                "Skipped %s prefix rows due to missing namespace dependencies in Nautobot.",
                skipped_missing_namespace_dependencies,
            )

        return loaded_prefixes, skipped_missing_dependencies

    @staticmethod
    def _aggregate_prefixes(normalized_prefix_rows: list[dict]) -> set[str]:
        """Return prefixes that appear with multiple VLAN values."""
        prefix_vlan_map: dict[str, set[int]] = {}
        for row in normalized_prefix_rows:
            prefix = row["prefix"]
            vlan = row["vlan__vid"]
            if vlan is None:
                continue
            prefix_vlan_map.setdefault(prefix, set()).add(vlan)
        return {prefix for prefix, vlans in prefix_vlan_map.items() if len(vlans) > 1}
