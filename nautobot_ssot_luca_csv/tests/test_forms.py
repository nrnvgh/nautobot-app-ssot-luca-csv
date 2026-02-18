"""Test lucacsv forms."""

from django.test import TestCase

from nautobot_ssot_luca_csv import forms


class LucaCSVTest(TestCase):
    """Test LucaCSV forms."""

    def test_specifying_all_fields_success(self):
        form = forms.LucaCSVForm(
            data={
                "name": "Development",
                "description": "Development Testing",
            }
        )
        self.assertTrue(form.is_valid())
        self.assertTrue(form.save())

    def test_specifying_only_required_success(self):
        form = forms.LucaCSVForm(
            data={
                "name": "Development",
            }
        )
        self.assertTrue(form.is_valid())
        self.assertTrue(form.save())

    def test_validate_name_lucacsv_is_required(self):
        form = forms.LucaCSVForm(data={"description": "Development Testing"})
        self.assertFalse(form.is_valid())
        self.assertIn("This field is required.", form.errors["name"])
