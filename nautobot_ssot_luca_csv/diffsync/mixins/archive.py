"""Archive and CSV parsing helpers for Luca CSV adapters."""

import csv
import io
import os
import tarfile
import zipfile


class ArchiveParsingMixin:
    """Shared archive/csv parsing methods for remote adapters."""

    def _read_archive_bytes(self) -> bytes:
        """Read uploaded archive data from the job input."""
        if self.archive_file is None:
            raise ValueError("No source archive file was provided.")

        try:
            self.archive_file.seek(0)
        except (AttributeError, OSError):
            pass

        data = self.archive_file.read()
        if not data:
            raise ValueError("Uploaded source archive is empty.")
        return data

    def _read_csv_members_from_archive(self, archive_bytes: bytes) -> dict[str, dict]:
        """Extract CSV members from ZIP or TAR-family archives."""
        members: dict[str, dict] = {}
        stream = io.BytesIO(archive_bytes)

        if zipfile.is_zipfile(stream):
            stream.seek(0)
            with zipfile.ZipFile(stream) as archive:
                for member in archive.namelist():
                    if not member.lower().endswith(".csv"):
                        continue
                    if self._is_ignored_archive_member(member):
                        continue
                    with archive.open(member) as csv_file:
                        members[member] = self._csv_rows_from_bytes(csv_file.read(), member)
            return members

        stream.seek(0)
        if tarfile.is_tarfile(stream):
            stream.seek(0)
            with tarfile.open(fileobj=stream, mode="r:*") as archive:
                for member in archive.getmembers():
                    if not member.isfile() or not member.name.lower().endswith(".csv"):
                        continue
                    if self._is_ignored_archive_member(member.name):
                        continue
                    csv_file = archive.extractfile(member)
                    if csv_file is None:
                        continue
                    members[member.name] = self._csv_rows_from_bytes(csv_file.read(), member.name)
            return members

        raise ValueError("Unsupported archive format. Upload ZIP, TAR, TGZ, or TAR.GZ.")

    def _csv_rows_from_bytes(self, csv_bytes: bytes, member_name: str) -> dict:
        """Decode a CSV payload into normalized rows."""
        try:
            decoded = csv_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError(
                f"CSV file '{member_name}' is not valid UTF-8 text. "
                "If this archive was created on macOS, remove '__MACOSX' and '._*' metadata entries and retry."
            ) from exc
        reader = csv.DictReader(io.StringIO(decoded))
        if not reader.fieldnames:
            raise ValueError(f"CSV file '{member_name}' does not contain a header row.")

        normalized_rows: list[dict] = []
        for raw_row in reader:
            row: dict = {}
            for key, value in raw_row.items():
                if key is None:
                    continue
                row[key] = value.strip() if isinstance(value, str) else value
            normalized_rows.append(row)
        return {"headers": list(reader.fieldnames), "rows": normalized_rows}

    @staticmethod
    def _is_ignored_archive_member(member_name: str) -> bool:
        """Return true if an archive member is a known metadata artifact."""
        basename = os.path.basename(member_name)
        normalized = member_name.replace("\\", "/")
        return (
            "/__MACOSX/" in f"/{normalized}"
            or basename.startswith("._")
            or basename == ".DS_Store"
        )

    def _get_member_by_basename(self, csv_members: dict[str, dict], expected_basename: str) -> tuple[str, dict]:
        """Get one archive member by exact base filename."""
        for member_name, sheet_data in csv_members.items():
            if os.path.basename(member_name) == expected_basename:
                return member_name, sheet_data

        raise ValueError(f"Archive is missing required CSV file '{expected_basename}'.")

    @staticmethod
    def _validate_required_columns(
        member_name: str, available_headers: list[str], required_headers: tuple[str, ...]
    ) -> None:
        """Validate a CSV contains all required columns."""
        missing_headers = [header for header in required_headers if header not in available_headers]
        if missing_headers:
            raise ValueError(
                f"CSV file '{member_name}' is missing required columns: {', '.join(missing_headers)}"
            )
