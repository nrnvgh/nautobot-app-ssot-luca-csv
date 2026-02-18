"""Menu items."""

from nautobot.apps.ui import NavMenuAddButton, NavMenuGroup, NavMenuItem, NavMenuTab

items = (
    NavMenuItem(
        link="plugins:nautobot_ssot_luca_csv:lucacsv_list",
        name="Nautobot Ssot Luca Csv",
        permissions=["nautobot_ssot_luca_csv.view_lucacsv"],
        buttons=(
            NavMenuAddButton(
                link="plugins:nautobot_ssot_luca_csv:lucacsv_add",
                permissions=["nautobot_ssot_luca_csv.add_lucacsv"],
            ),
        ),
    ),
)

menu_items = (
    NavMenuTab(
        name="Apps",
        groups=(NavMenuGroup(name="Nautobot Ssot Luca Csv", items=tuple(items)),),
    ),
)
