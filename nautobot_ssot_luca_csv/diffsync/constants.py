"""Constants for Luca CSV DiffSync adapters."""

DEVICE_STATUS_TO_USE_AFTER_UPDATE = "Provisioning"
DEVICE_RACK_FACE_DEFAULT = "front"
INTERFACE_STATUS_DEFAULT = "Active"
CABLE_STATUS_DEFAULT = "Connected"
PREFIX_STATUS_DEFAULT = "Active"
PREFIX_TYPE_DEFAULT = "container"
DEFAULT_NAMESPACE = "IT-Global"
DEFAULT_TENANT = "NGC"
BLUEFIELD2_MODEL_NAME = "BlueField-2"
BLUEFIELD_MODEL_PREFIX = "bluefield"
BLUEFIELD2_MANUFACTURER = "Mellanox"
BLUEFIELD_MANUFACTURER = "NVIDIA"
CHILD_DEVICE_NAME_SUFFIX = "-dpu"
INTERFACE_WITHOUT_LINK_TOKEN = "UNUSED"  # noqa: S105
MANAGEMENT_LEAF_DEVICE_ROLE = "SMN-Leaf"
SMN_CONSOLE_DEVICE_ROLE = "SMN-Console"
OOBSW_DEVICE_ROLE = "OOB-Switch"
UPLINK_INTERFACE_ROLE = "Uplink"
DOWNLINK_INTERFACE_ROLE = "Downlink"
CROSSLINK_INTERFACE_ROLE = "Crosslink"
VIRTUAL_INTERFACE_TYPES = ("virtual",)

INTERFACE_MTU_BY_CONNECTOR = {
    "lc-apc": 9200,
    "lc-upc": 9200,
    "mpo": 9200,
    "rj-45": 1500,
    "dac-passive": 9200,
    "other": 1500,
    "lc": 9200,
}

DEVICE_CSV_NAME = "Device Locations.csv"
P2P_CSV_SUFFIX = " P2P.csv"
CONSOLE_P2P_CSV_NAME = "Console P2P.csv"
POWER_P2P_CSV_NAME = "Power P2P.csv"
PREFIX_ASSIGNMENTS_CSV_NAME = "Prefix Assignments.csv"

DEVICE_REQUIRED_COLUMNS = (
    "Hostname",
    "Make",
    "Model",
    "Role",
    "Site",
    "Room",
    "Rack",
    "Position",
    "Serial Number",
)
DEVICE_OPTIONAL_COLUMNS = ("MAC Address",)
PREFIX_REQUIRED_COLUMNS = (
    "Role",
    "Prefix",
    "Child CIDR",
    "Family",
    "VLAN",
    "Namespace",
    "VRF",
)

P2P_REQUIRED_COLUMNS = (
    "A_DEVICE",
    "A_PORT",
    "A_INTERFACE_TYPE",
    "A_OPTIC_TYPE",
    "A_CONNECTOR_TYPE",
    "B_DEVICE",
    "B_PORT",
    "B_INTERFACE_TYPE",
    "B_OPTIC_TYPE",
    "B_CONNECTOR_TYPE",
    "CABLE_TYPE",
    "SPEED",
    "MTU",
    "VLAN",
)
P2P_OPTIONAL_COLUMNS = (
    "VRF",
    "A_PARENT_DEVICE",
    "A_PARENT_DEVICE_BAY",
    "A_CARD_MODEL",
    "A_CARD_SLOT",
    "A_PORT_LABEL",
    "A_PORT_MAC_ADDRESS",
    "B_PORT_LABEL",
    "B_PORT_MAC_ADDRESS",
)

CONSOLE_P2P_REQUIRED_COLUMNS = (
    "A_DEVICE",
    "A_PORT",
    "A_CONNECTOR_TYPE",
    "B_DEVICE",
    "B_PORT",
    "B_CONNECTOR_TYPE",
    "CABLE_TYPE",
)

POWER_P2P_REQUIRED_COLUMNS = (
    "A_DEVICE",
    "A_PORT",
    "A_CONNECTOR_TYPE",
    "B_DEVICE",
    "B_PORT",
    "B_CONNECTOR_TYPE",
    "PHASE",
    "CIRCUIT_BREAKER_ID",
)
