"""Create fixtures for tests."""

from nautobot_ssot_luca_csv.models import LucaCSV


def create_lucacsv():
    """Fixture to create necessary number of LucaCSV for tests."""
    LucaCSV.objects.create(name="Test One")
    LucaCSV.objects.create(name="Test Two")
    LucaCSV.objects.create(name="Test Three")
