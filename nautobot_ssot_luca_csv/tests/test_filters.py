"""Test LucaCSV Filter."""

from nautobot.apps.testing import FilterTestCases

from nautobot_ssot_luca_csv import filters, models
from nautobot_ssot_luca_csv.tests import fixtures


class LucaCSVFilterTestCase(FilterTestCases.FilterTestCase):
    """LucaCSV Filter Test Case."""

    queryset = models.LucaCSV.objects.all()
    filterset = filters.LucaCSVFilterSet
    generic_filter_tests = (
        ("id",),
        ("created",),
        ("last_updated",),
        ("name",),
    )

    @classmethod
    def setUpTestData(cls):
        """Setup test data for LucaCSV Model."""
        fixtures.create_lucacsv()

    def test_q_search_name(self):
        """Test using Q search with name of LucaCSV."""
        params = {"q": "Test One"}
        self.assertEqual(self.filterset(params, self.queryset).qs.count(), 1)

    def test_q_invalid(self):
        """Test using invalid Q search for LucaCSV."""
        params = {"q": "test-five"}
        self.assertEqual(self.filterset(params, self.queryset).qs.count(), 0)
