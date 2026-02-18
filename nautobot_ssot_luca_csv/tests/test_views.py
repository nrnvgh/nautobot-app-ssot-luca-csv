"""Unit tests for views."""

from nautobot.apps.testing import ViewTestCases

from nautobot_ssot_luca_csv import models
from nautobot_ssot_luca_csv.tests import fixtures


class LucaCSVViewTest(ViewTestCases.PrimaryObjectViewTestCase):
    # pylint: disable=too-many-ancestors
    """Test the LucaCSV views."""

    model = models.LucaCSV
    bulk_edit_data = {"description": "Bulk edit views"}
    form_data = {
        "name": "Test 1",
        "description": "Initial model",
    }

    update_data = {
        "name": "Test 2",
        "description": "Updated model",
    }

    @classmethod
    def setUpTestData(cls):
        fixtures.create_lucacsv()
