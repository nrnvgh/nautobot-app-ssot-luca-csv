"""Test LucaCSV."""

from nautobot.apps.testing import ModelTestCases

from nautobot_ssot_luca_csv import models
from nautobot_ssot_luca_csv.tests import fixtures


class TestLucaCSV(ModelTestCases.BaseModelTestCase):
    """Test LucaCSV."""

    model = models.LucaCSV

    @classmethod
    def setUpTestData(cls):
        """Create test data for LucaCSV Model."""
        super().setUpTestData()
        # Create 3 objects for the model test cases.
        fixtures.create_lucacsv()

    def test_create_lucacsv_only_required(self):
        """Create with only required fields, and validate null description and __str__."""
        lucacsv = models.LucaCSV.objects.create(name="Development")
        self.assertEqual(lucacsv.name, "Development")
        self.assertEqual(lucacsv.description, "")
        self.assertEqual(str(lucacsv), "Development")

    def test_create_lucacsv_all_fields_success(self):
        """Create LucaCSV with all fields."""
        lucacsv = models.LucaCSV.objects.create(name="Development", description="Development Test")
        self.assertEqual(lucacsv.name, "Development")
        self.assertEqual(lucacsv.description, "Development Test")
