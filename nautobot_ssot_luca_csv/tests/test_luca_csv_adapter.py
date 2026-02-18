"""Test Luca CSV adapter."""

import json
import uuid
from unittest.mock import MagicMock

from django.contrib.contenttypes.models import ContentType
from nautobot.extras.models import Job, JobResult
from nautobot.core.testing import TransactionTestCase
from nautobot_ssot_luca_csv.diffsync.adapters.luca_csv import LucaCsvAdapter
from nautobot_ssot_luca_csv.jobs import LucaCsvDataSource


def load_json(path):
    """Load a json file."""
    with open(path, encoding="utf-8") as file:
        return json.loads(file.read())


DEVICE_FIXTURE = load_json("./nautobot_ssot_luca_csv/tests/fixtures/get_devices.json")


class TestLucaCsvAdapterTestCase(TransactionTestCase):
    """Test NautobotSsotLucaCsvAdapter class."""

    databases = ("default", "job_logs")

    def setUp(self):  # pylint: disable=invalid-name
        """Initialize test case."""
        self.luca_csv_client = MagicMock()
        self.luca_csv_client.get_devices.return_value = DEVICE_FIXTURE

        self.job = LucaCsvDataSource()
        self.job.job_result = JobResult.objects.create(name=self.job.class_path)
        self.luca_csv = LucaCsvAdapter(job=self.job, sync=None, client=self.luca_csv_client)

    def test_data_loading(self):
        """Test Nautobot Ssot Luca Csv load() function."""
        # self.luca_csv.load()
        # self.assertEqual(
        #     {dev["name"] for dev in DEVICE_FIXTURE},
        #     {dev.get_unique_id() for dev in self.luca_csv.get_all("device")},
        # )
