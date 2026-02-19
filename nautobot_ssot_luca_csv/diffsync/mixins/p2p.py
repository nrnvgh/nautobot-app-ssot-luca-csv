"""P2P, interface, and cable mapping helpers for Luca CSV adapters."""

import os

from nautobot_ssot_luca_csv.diffsync import constants as adapter_constants
from nautobot_ssot_luca_csv.diffsync.models import CableSSoTModel, ChildDeviceSSoTModel, DeviceSSoTModel, InterfaceSSoTModel


class P2PMappingMixin:
    """Shared P2P parsing and mapping methods."""

    @staticmethod
    def _normalize_mac_address(value: str | None) -> str | None:
        """Normalize MAC input to lowercase colon-delimited format."""
        normalized = P2PMappingMixin._normalize_nullable_text(value)
        if normalized is None:
            return None
        compact = normalized.replace("-", "").replace(":", "").replace(".", "").lower()
        if len(compact) == 12 and all(character in "0123456789abcdef" for character in compact):
            return ":".join(compact[index : index + 2] for index in range(0, 12, 2))
        return normalized.lower()

    @staticmethod
    def _normalize_device_locations_mac(value: str | None) -> str | None:
        """Normalize Device Locations MAC value."""
        return P2PMappingMixin._normalize_mac_address(value)

    def _parse_p2p_members(self, csv_members: dict[str, dict]) -> dict:
        """Validate and normalize P2P CSV files."""
        p2p_members = {
            member_name: sheet_data
            for member_name, sheet_data in csv_members.items()
            if os.path.basename(member_name).endswith(adapter_constants.P2P_CSV_SUFFIX)
        }
        if not p2p_members:
            raise ValueError(
                f"Archive must include at least one '*{adapter_constants.P2P_CSV_SUFFIX}' file for device-and-p2p ingestion."
            )

        normalized_links: list[dict] = []
        for member_name, sheet_data in p2p_members.items():
            basename = os.path.basename(member_name)
            required_headers = adapter_constants.P2P_REQUIRED_COLUMNS
            if basename == adapter_constants.CONSOLE_P2P_CSV_NAME:
                required_headers = adapter_constants.CONSOLE_P2P_REQUIRED_COLUMNS
            elif basename == adapter_constants.POWER_P2P_CSV_NAME:
                required_headers = adapter_constants.POWER_P2P_REQUIRED_COLUMNS

            self._validate_required_columns(
                member_name=member_name,
                available_headers=sheet_data["headers"],
                required_headers=required_headers,
            )

            if basename in (adapter_constants.CONSOLE_P2P_CSV_NAME, adapter_constants.POWER_P2P_CSV_NAME):
                continue

            for row in sheet_data["rows"]:
                normalized_link = {
                    "a_device_name": row.get("A_DEVICE"),
                    "a_interface_name": row.get("A_PORT"),
                    "a_interface_type": row.get("A_INTERFACE_TYPE"),
                    "a_optic_type": row.get("A_OPTIC_TYPE"),
                    "a_connector_type": row.get("A_CONNECTOR_TYPE"),
                    "b_device_name": row.get("B_DEVICE"),
                    "b_interface_name": row.get("B_PORT"),
                    "b_interface_type": row.get("B_INTERFACE_TYPE"),
                    "b_optic_type": row.get("B_OPTIC_TYPE"),
                    "b_connector_type": row.get("B_CONNECTOR_TYPE"),
                    "cable_type": row.get("CABLE_TYPE"),
                    "speed": row.get("SPEED"),
                    "mtu": row.get("MTU"),
                    "vlan": row.get("VLAN"),
                    "vrf": row.get("VRF"),
                    "a_parent_device_name": row.get("A_PARENT_DEVICE"),
                    "a_parent_device_bay": row.get("A_PARENT_DEVICE_BAY"),
                    "a_card_model": row.get("A_CARD_MODEL"),
                    "a_card_slot": row.get("A_CARD_SLOT"),
                    "a_port_label": row.get("A_PORT_LABEL"),
                    "a_port_mac_address": row.get("A_PORT_MAC_ADDRESS"),
                    "b_port_label": row.get("B_PORT_LABEL"),
                    "b_port_mac_address": row.get("B_PORT_MAC_ADDRESS"),
                }
                if not normalized_link["a_device_name"] and not normalized_link["b_device_name"]:
                    continue
                normalized_links.append(normalized_link)

        self._normalized_p2p_links = normalized_links
        return {"file_count": len(p2p_members), "link_count": len(normalized_links), "normalized_links": normalized_links}

    @staticmethod
    def _normalize_nullable_text(value: str | int | None) -> str | None:
        """Normalize optional text where blank/n-a should be null."""
        if value is None:
            return None
        normalized = str(value).strip()
        if not normalized or normalized.lower() == "n/a":
            return None
        return normalized

    @staticmethod
    def _derive_card_child_device_name(parent_device_name: str, slot_value: str) -> str:
        """Derive LUCA-style child device name from parent and slot."""
        return f"{parent_device_name}{adapter_constants.CHILD_DEVICE_NAME_SUFFIX}{slot_value}"

    def _resolve_card_child_manufacturer(self, card_model: str, parent_manufacturer: str | None) -> str | None:
        """Resolve child device manufacturer using LUCA card heuristic."""
        normalized_card_model = card_model.strip()
        if normalized_card_model == adapter_constants.BLUEFIELD2_MODEL_NAME:
            return adapter_constants.BLUEFIELD2_MANUFACTURER
        if normalized_card_model.lower().startswith(adapter_constants.BLUEFIELD_MODEL_PREFIX):
            return adapter_constants.BLUEFIELD_MANUFACTURER
        return parent_manufacturer

    def _get_effective_link_device_name(self, normalized_link: dict, side: str) -> str | None:
        """Return device name for interface/cable endpoint resolution."""
        parent_ingested_device_names = getattr(self, "_parent_ingested_device_names", set())
        card_child_device_names = getattr(self, "_card_child_device_names", set())
        device_name = normalized_link.get(f"{side}_device_name")
        if side != "a" or not device_name:
            return device_name

        if self._normalize_nullable_text(normalized_link.get("a_parent_device_name")):
            return device_name

        card_model = self._normalize_nullable_text(normalized_link.get("a_card_model"))
        card_slot = self._normalize_nullable_text(normalized_link.get("a_card_slot"))
        if not card_model or not card_slot:
            return device_name
        if device_name not in parent_ingested_device_names:
            return device_name
        child_device_name = self._derive_card_child_device_name(device_name, card_slot)
        if child_device_name in card_child_device_names:
            return child_device_name
        return device_name

    def _load_child_devices_from_links(
        self,
        normalized_links: list[dict],
        loaded_device_names: set[str],
        loaded_device_roles: dict[str, str],
        loaded_device_models: dict[str, DeviceSSoTModel],
        parent_ingested_device_names: set[str],
    ) -> int:
        """Create child devices for supported parent-column and card-model flows."""
        self._parent_ingested_device_names = set(parent_ingested_device_names)
        self._card_child_device_names = set()
        loaded_children = 0
        skipped_incomplete_card_data = 0
        skipped_missing_parent_bay = 0
        skipped_missing_parent_mapping = 0
        skipped_parent_not_ingested = 0
        skipped_missing_parent_in_source_models = 0
        skipped_missing_manufacturer = 0
        skipped_missing_child_model = 0
        skipped_already_present = 0
        child_with_parent_bay_mapping = 0
        parent_not_ingested_samples: list[str] = []
        for normalized_link in normalized_links:
            explicit_parent_device_name = self._normalize_nullable_text(normalized_link.get("a_parent_device_name"))
            explicit_parent_bay = self._normalize_nullable_text(normalized_link.get("a_parent_device_bay"))
            if explicit_parent_device_name:
                if not explicit_parent_bay:
                    skipped_missing_parent_bay += 1
                    if self.job:
                        self.job.logger.warning(
                            (
                                "Skipping child-device row: skip_reason=missing_parent_bay "
                                "child_device=%s parent_device=%s"
                            ),
                            normalized_link.get("a_device_name"),
                            explicit_parent_device_name,
                        )
                    continue

                child_device_name = self._normalize_nullable_text(normalized_link.get("a_device_name"))
                if not child_device_name:
                    skipped_missing_parent_mapping += 1
                    if self.job:
                        self.job.logger.warning(
                            (
                                "Skipping child-device row: skip_reason=missing_child_name_for_parent_flow "
                                "parent_device=%s parent_bay=%s"
                            ),
                            explicit_parent_device_name,
                            explicit_parent_bay,
                        )
                    continue

                if explicit_parent_device_name not in self._parent_ingested_device_names:
                    skipped_parent_not_ingested += 1
                    if len(parent_not_ingested_samples) < 10:
                        parent_not_ingested_samples.append(explicit_parent_device_name)
                    if self.job:
                        self.job.logger.warning(
                            (
                                "Skipping child-device row: skip_reason=parent_not_ingested "
                                "parent_device=%s child_device=%s parent_bay=%s"
                            ),
                            explicit_parent_device_name,
                            child_device_name,
                            explicit_parent_bay,
                        )
                    continue

                parent_device = loaded_device_models.get(explicit_parent_device_name)
                if parent_device is None:
                    skipped_missing_parent_in_source_models += 1
                    if self.job:
                        self.job.logger.warning(
                            (
                                "Skipping child-device row: skip_reason=missing_parent_mapping "
                                "parent_device=%s child_device=%s parent_bay=%s"
                            ),
                            explicit_parent_device_name,
                            child_device_name,
                            explicit_parent_bay,
                        )
                    continue

                if child_device_name in loaded_device_names:
                    skipped_already_present += 1
                    continue

                child_manufacturer = parent_device.device_type__manufacturer__name
                if not child_manufacturer:
                    skipped_missing_manufacturer += 1
                    if self.job:
                        self.job.logger.warning(
                            (
                                "Skipping parent-column child device '%s' due to missing manufacturer context "
                                "(parent=%s)."
                            ),
                            child_device_name,
                            explicit_parent_device_name,
                        )
                    continue

                parent_model = self._normalize_nullable_text(parent_device.device_type__model)
                if not parent_model:
                    skipped_missing_child_model += 1
                    if self.job:
                        self.job.logger.warning(
                            (
                                "Skipping parent-column child device '%s' due to missing parent model context "
                                "(parent=%s)."
                            ),
                            child_device_name,
                            explicit_parent_device_name,
                        )
                    continue
                child_device_model_name = f"{parent_model.split()[0]} Node"

                child_device_model = ChildDeviceSSoTModel(
                    serial=f"{parent_device.serial}{adapter_constants.CHILD_DEVICE_NAME_SUFFIX}parent{explicit_parent_bay}",
                    name=child_device_name,
                    status__name=parent_device.status__name,
                    role__name=parent_device.role__name,
                    device_type__model=child_device_model_name,
                    device_type__manufacturer__name=child_manufacturer,
                    tenant__name=parent_device.tenant__name or adapter_constants.DEFAULT_TENANT,
                    parent_bay__device__name=parent_device.name,
                    parent_bay__name=explicit_parent_bay,
                    location__name=parent_device.location__name,
                    rack__name=None,
                    rack__location__name=None,
                    position=None,
                    face="",
                    example_custom_field=parent_device.example_custom_field,
                )
                child_with_parent_bay_mapping += 1
                self.add(child_device_model)
                loaded_device_names.add(child_device_name)
                loaded_device_roles[child_device_name] = child_device_model.role__name
                loaded_device_models[child_device_name] = child_device_model
                loaded_children += 1
                continue

            card_model = self._normalize_nullable_text(normalized_link.get("a_card_model"))
            card_slot = self._normalize_nullable_text(normalized_link.get("a_card_slot"))
            if bool(card_model) != bool(card_slot):
                skipped_incomplete_card_data += 1
                if self.job:
                    self.job.logger.warning(
                        (
                            "Skipping child-device row: skip_reason=incomplete_card_data "
                            "a_device=%s card_model=%s card_slot=%s"
                        ),
                        normalized_link.get("a_device_name"),
                        normalized_link.get("a_card_model"),
                        normalized_link.get("a_card_slot"),
                    )
            if not card_model or not card_slot:
                continue

            parent_device_name = self._normalize_nullable_text(normalized_link.get("a_device_name"))
            if not parent_device_name:
                skipped_missing_parent_mapping += 1
                if self.job:
                    self.job.logger.warning(
                        "Skipping child-device row: skip_reason=missing_parent_mapping card_model=%s card_slot=%s",
                        card_model,
                        card_slot,
                    )
                continue

            if parent_device_name not in self._parent_ingested_device_names:
                skipped_parent_not_ingested += 1
                if len(parent_not_ingested_samples) < 10:
                    parent_not_ingested_samples.append(parent_device_name)
                if self.job:
                    self.job.logger.warning(
                        (
                            "Skipping child-device row: skip_reason=parent_not_ingested "
                            "parent_device=%s card_model=%s card_slot=%s"
                        ),
                        parent_device_name,
                        card_model,
                        card_slot,
                    )
                continue

            parent_device = loaded_device_models.get(parent_device_name)
            if parent_device is None:
                skipped_missing_parent_in_source_models += 1
                if self.job:
                    self.job.logger.warning(
                        (
                            "Skipping child-device row: skip_reason=missing_parent_mapping "
                            "parent_device=%s card_model=%s card_slot=%s"
                        ),
                        parent_device_name,
                        card_model,
                        card_slot,
                    )
                continue

            child_device_name = self._derive_card_child_device_name(parent_device_name, card_slot)
            if child_device_name in loaded_device_names:
                skipped_already_present += 1
                continue

            child_manufacturer = self._resolve_card_child_manufacturer(
                card_model=card_model,
                parent_manufacturer=parent_device.device_type__manufacturer__name,
            )
            if not child_manufacturer:
                skipped_missing_manufacturer += 1
                if self.job:
                    self.job.logger.warning(
                        (
                            "Skipping card child device '%s' due to missing manufacturer context "
                            "(card_model=%s, parent=%s)."
                        ),
                        child_device_name,
                        card_model,
                        parent_device_name,
                    )
                continue

            child_device_model = ChildDeviceSSoTModel(
                serial=f"{parent_device.serial}{adapter_constants.CHILD_DEVICE_NAME_SUFFIX}{card_slot}",
                name=child_device_name,
                status__name=parent_device.status__name,
                role__name=parent_device.role__name,
                device_type__model=card_model,
                device_type__manufacturer__name=child_manufacturer,
                tenant__name=parent_device.tenant__name or adapter_constants.DEFAULT_TENANT,
                parent_bay__device__name=parent_device.name,
                parent_bay__name=card_slot,
                location__name=parent_device.location__name,
                rack__name=None,
                rack__location__name=None,
                position=None,
                face="",
                example_custom_field=parent_device.example_custom_field,
            )
            child_with_parent_bay_mapping += 1
            self.add(child_device_model)
            loaded_device_names.add(child_device_name)
            loaded_device_roles[child_device_name] = child_device_model.role__name
            loaded_device_models[child_device_name] = child_device_model
            self._card_child_device_names.add(child_device_name)
            loaded_children += 1

        if self.job and (
            skipped_missing_parent_bay
            or skipped_incomplete_card_data
            or skipped_missing_parent_mapping
            or skipped_parent_not_ingested
            or skipped_missing_parent_in_source_models
            or skipped_missing_manufacturer
            or skipped_missing_child_model
            or skipped_already_present
        ):
            self.job.logger.info(
                (
                    "Child-device parse summary: loaded=%s missing_parent_bay=%s incomplete_card=%s "
                    "missing_parent_mapping=%s parent_not_ingested=%s missing_parent_source_model=%s "
                    "missing_manufacturer=%s missing_child_model=%s already_present=%s mapped_with_parent_bay=%s"
                ),
                loaded_children,
                skipped_missing_parent_bay,
                skipped_incomplete_card_data,
                skipped_missing_parent_mapping,
                skipped_parent_not_ingested,
                skipped_missing_parent_in_source_models,
                skipped_missing_manufacturer,
                skipped_missing_child_model,
                skipped_already_present,
                child_with_parent_bay_mapping,
            )
        return loaded_children

    @staticmethod
    def _to_int(value: str | int | None) -> int | None:
        """Convert numeric-looking CSV value to int."""
        if value is None:
            return None
        if isinstance(value, int):
            return value
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return None
            try:
                return int(stripped)
            except ValueError:
                return None
        return None

    def _load_interfaces_from_links(
        self,
        normalized_links: list[dict],
        loaded_device_names: set[str],
        loaded_device_roles: dict[str, str],
        loaded_device_mgmt_macs: dict[str, str],
    ) -> int:
        """Create InterfaceSSoTModel objects from normalized P2P links."""
        seen_keys: set[tuple[str, str]] = set()
        loaded_interfaces = 0

        for normalized_link in normalized_links:
            for side in ("a", "b"):
                interface_model_data = self._map_interface_from_link(
                    normalized_link=normalized_link,
                    side=side,
                    loaded_device_names=loaded_device_names,
                    loaded_device_roles=loaded_device_roles,
                    loaded_device_mgmt_macs=loaded_device_mgmt_macs,
                )
                if interface_model_data is None:
                    continue

                interface_key = (
                    interface_model_data["device__name"],
                    interface_model_data["name"],
                )
                if interface_key in seen_keys:
                    continue

                self.add(InterfaceSSoTModel(**interface_model_data))
                seen_keys.add(interface_key)
                loaded_interfaces += 1

        return loaded_interfaces

    def _map_interface_from_link(
        self,
        normalized_link: dict,
        side: str,
        loaded_device_names: set[str],
        loaded_device_roles: dict[str, str],
        loaded_device_mgmt_macs: dict[str, str],
    ) -> dict | None:
        """Map one side of a normalized P2P link into InterfaceSSoTModel kwargs."""
        if side not in {"a", "b"}:
            return None

        other_side = "b" if side == "a" else "a"
        device_name = self._get_effective_link_device_name(normalized_link=normalized_link, side=side)
        interface_name = normalized_link.get(f"{side}_interface_name")
        if not device_name or not interface_name:
            return None
        if device_name not in loaded_device_names:
            return None

        other_device_name = self._get_effective_link_device_name(normalized_link=normalized_link, side=other_side)
        other_interface_name = normalized_link.get(f"{other_side}_interface_name")
        description = None
        if other_device_name and other_interface_name:
            description = f"{other_device_name}:{other_interface_name}"
        elif other_device_name:
            description = other_device_name

        interface_type = normalized_link.get(f"{side}_interface_type")
        mgmt_only = self._is_mgmt_link(
            normalized_link=normalized_link,
            side=side,
            loaded_device_roles=loaded_device_roles,
        )
        mac_address = self._normalize_mac_address(normalized_link.get(f"{side}_port_mac_address"))
        if (
            side == "a"
            and mgmt_only
            and isinstance(interface_type, str)
            and interface_type.strip().lower() not in adapter_constants.VIRTUAL_INTERFACE_TYPES
            and not mac_address
        ):
            mac_address = loaded_device_mgmt_macs.get(device_name)
        interface_model_data = {
            "device__name": device_name,
            "name": interface_name,
            "description": description,
            "enabled": True,
            "label": normalized_link.get(f"{side}_port_label") or "",
            "mac_address": mac_address,
            "mgmt_only": mgmt_only,
            "mtu": self._resolve_interface_mtu(normalized_link=normalized_link, side=side),
            "role__name": self._get_link_interface_role(normalized_link=normalized_link, side=side),
            "speed": self._parse_interface_speed(normalized_link.get("speed")),
            "status__name": adapter_constants.INTERFACE_STATUS_DEFAULT,
            "type": interface_type,
        }
        return interface_model_data

    def _load_cables_from_links(
        self,
        normalized_links: list[dict],
        loaded_device_names: set[str],
        loaded_interface_keys: set[tuple[str, str]],
    ) -> int:
        """Create CableSSoTModel objects from normalized P2P links."""
        seen_keys: set[tuple[str, ...]] = set()
        loaded_cables = 0

        for normalized_link in normalized_links:
            cable_model_data = self._map_cable_from_link(
                normalized_link=normalized_link,
                loaded_device_names=loaded_device_names,
                loaded_interface_keys=loaded_interface_keys,
            )
            if cable_model_data is None:
                continue

            cable_key = (
                cable_model_data["termination_a__device__name"],
                cable_model_data["termination_a__name"],
                cable_model_data["termination_a__app_label"],
                cable_model_data["termination_a__model"],
                cable_model_data["termination_b__device__name"],
                cable_model_data["termination_b__name"],
                cable_model_data["termination_b__app_label"],
                cable_model_data["termination_b__model"],
            )
            if cable_key in seen_keys:
                continue

            self.add(CableSSoTModel(**cable_model_data))
            seen_keys.add(cable_key)
            loaded_cables += 1

        return loaded_cables

    def _map_cable_from_link(
        self,
        normalized_link: dict,
        loaded_device_names: set[str],
        loaded_interface_keys: set[tuple[str, str]],
    ) -> dict | None:
        """Map one normalized P2P row to a CableSSoTModel using source A/B orientation."""
        a_device_name = self._get_effective_link_device_name(normalized_link=normalized_link, side="a")
        a_interface_name = normalized_link.get("a_interface_name")
        b_device_name = self._get_effective_link_device_name(normalized_link=normalized_link, side="b")
        b_interface_name = normalized_link.get("b_interface_name")
        cable_type = normalized_link.get("cable_type")

        if not a_device_name or not a_interface_name:
            return None
        if not b_device_name or b_device_name == adapter_constants.INTERFACE_WITHOUT_LINK_TOKEN:
            return None
        if not b_interface_name:
            return None
        if not cable_type:
            return None
        if a_device_name not in loaded_device_names or b_device_name not in loaded_device_names:
            return None
        if (a_device_name, a_interface_name) not in loaded_interface_keys:
            return None
        if (b_device_name, b_interface_name) not in loaded_interface_keys:
            return None

        cable_model_data = {
            "termination_a__device__name": a_device_name,
            "termination_a__name": a_interface_name,
            "termination_a__app_label": "dcim",
            "termination_a__model": "interface",
            "termination_b__device__name": b_device_name,
            "termination_b__name": b_interface_name,
            "termination_b__app_label": "dcim",
            "termination_b__model": "interface",
            "status__name": adapter_constants.CABLE_STATUS_DEFAULT,
            "type": str(cable_type).lower(),
        }
        return cable_model_data

    def _is_mgmt_link(self, normalized_link: dict, side: str, loaded_device_roles: dict[str, str]) -> bool:
        """Approximate LUCA mgmt_only behavior for A-side interfaces."""
        if side != "a":
            return False
        if self._link_is_uncabled(normalized_link):
            return False

        a_device_name = normalized_link.get("a_device_name")
        b_device_name = normalized_link.get("b_device_name")
        if not a_device_name or not b_device_name:
            return False

        a_device_role = loaded_device_roles.get(a_device_name)
        b_device_role = loaded_device_roles.get(b_device_name)
        if not a_device_role or not b_device_role:
            return False

        b_interface_role = self._get_link_b_interface_role(normalized_link)
        return (
            b_device_role == adapter_constants.MANAGEMENT_LEAF_DEVICE_ROLE
            and b_interface_role == adapter_constants.DOWNLINK_INTERFACE_ROLE
        ) or (
            a_device_role == adapter_constants.SMN_CONSOLE_DEVICE_ROLE
            and b_device_role == adapter_constants.OOBSW_DEVICE_ROLE
            and b_interface_role == adapter_constants.DOWNLINK_INTERFACE_ROLE
        )

    def _get_link_b_interface_role(self, normalized_link: dict) -> str | None:
        """Return B-side inferred role using LUCA-style link role rules."""
        if self._link_is_crosslink(normalized_link):
            return adapter_constants.CROSSLINK_INTERFACE_ROLE
        if self._link_is_uncabled(normalized_link):
            return None
        return adapter_constants.DOWNLINK_INTERFACE_ROLE

    def _get_link_interface_role(self, normalized_link: dict, side: str) -> str | None:
        """Return per-side interface role using LUCA-style A/B rules."""
        if side not in {"a", "b"}:
            return None
        if self._link_is_crosslink(normalized_link):
            return adapter_constants.CROSSLINK_INTERFACE_ROLE
        if self._link_is_uncabled(normalized_link):
            return None
        return adapter_constants.UPLINK_INTERFACE_ROLE if side == "a" else adapter_constants.DOWNLINK_INTERFACE_ROLE

    def _link_is_uncabled(self, normalized_link: dict) -> bool:
        """Return true for links that are intentionally uncabled."""
        b_device_name = normalized_link.get("b_device_name")
        return b_device_name == adapter_constants.INTERFACE_WITHOUT_LINK_TOKEN

    @staticmethod
    def _link_is_crosslink(normalized_link: dict) -> bool:
        """Return true for same-tier crosslink patterns used by LUCA."""
        device_roles_with_crosslinks = ("fw", "inet", "bbr")
        a_device_name = normalized_link.get("a_device_name")
        b_device_name = normalized_link.get("b_device_name")
        if not a_device_name or not b_device_name:
            return False

        a_chunks = a_device_name.split("-")
        b_chunks = b_device_name.split("-")
        if not a_chunks or not b_chunks:
            return False
        a_device_role = a_chunks[0][:-1]
        b_device_role = b_chunks[0][:-1]
        return a_device_role in device_roles_with_crosslinks and a_device_role == b_device_role

    def _resolve_interface_mtu(self, normalized_link: dict, side: str) -> int | None:
        """Return interface MTU as int, using connector-based defaults if missing."""
        mtu = self._to_int(normalized_link.get("mtu"))
        if mtu is not None:
            return mtu

        connector_type = normalized_link.get(f"{side}_connector_type")
        if not isinstance(connector_type, str):
            return None

        return adapter_constants.INTERFACE_MTU_BY_CONNECTOR.get(connector_type.strip().lower())

    @staticmethod
    def _parse_interface_speed(value: str | int | None) -> int | None:
        """Parse LUCA speed values like '100G' into integers."""
        if value is None:
            return None
        if isinstance(value, int):
            return value
        if not isinstance(value, str):
            return None

        stripped = value.strip()
        if not stripped:
            return None
        if stripped.endswith(("G", "g")):
            stripped = stripped[:-1]

        try:
            return int(stripped)
        except ValueError:
            return None
