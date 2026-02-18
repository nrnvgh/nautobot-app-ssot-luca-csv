"""Forms for nautobot_ssot_luca_csv."""

from django import forms
from nautobot.apps.constants import CHARFIELD_MAX_LENGTH
from nautobot.apps.forms import NautobotBulkEditForm, NautobotFilterForm, NautobotModelForm, TagsBulkEditFormMixin

from nautobot_ssot_luca_csv import models


class LucaCSVForm(NautobotModelForm):  # pylint: disable=too-many-ancestors
    """LucaCSV creation/edit form."""

    class Meta:
        """Meta attributes."""

        model = models.LucaCSV
        fields = "__all__"


class LucaCSVBulkEditForm(TagsBulkEditFormMixin, NautobotBulkEditForm):  # pylint: disable=too-many-ancestors
    """LucaCSV bulk edit form."""

    pk = forms.ModelMultipleChoiceField(queryset=models.LucaCSV.objects.all(), widget=forms.MultipleHiddenInput)
    description = forms.CharField(required=False, max_length=CHARFIELD_MAX_LENGTH)

    class Meta:
        """Meta attributes."""

        nullable_fields = [
            "description",
        ]


class LucaCSVFilterForm(NautobotFilterForm):
    """Filter form to filter searches."""

    model = models.LucaCSV
    field_order = ["q", "name"]

    q = forms.CharField(
        required=False,
        label="Search",
        help_text="Search within Name.",
    )
    name = forms.CharField(required=False, label="Name")
