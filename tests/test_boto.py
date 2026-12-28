"""
How to mock a boto3 client object/call
https://stackoverflow.com/a/37203856/14343465

Mocking boto3 S3 client method Python
https://stackoverflow.com/a/37144161/14343465
"""

from pathlib import Path
from typing import Any

import boto3
import pytest
from botocore.exceptions import ParamValidationError
from botocore.stub import Stubber
from pytest_mock import MockerFixture

from mgmt.aws import AwsStorageMgmt


def test_boto3_s3() -> None:
    client = boto3.client("s3")
    stubber = Stubber(client)
    list_buckets_response: dict[str, Any] = {
        "Owner": {"DisplayName": "name", "ID": "EXAMPLE123"},
        "Buckets": [{"CreationDate": "2016-05-25T16:55:48.000Z", "Name": "foo"}],
    }
    expected_params: dict[str, Any] = {}
    stubber.add_response("list_buckets", list_buckets_response, expected_params)
    with stubber:
        response = client.list_buckets()
    assert response == list_buckets_response


def test_boto3_error() -> None:
    client = boto3.client("s3")
    stubber = Stubber(client)
    stubber.add_client_error("upload_part_copy")
    stubber.activate()
    with pytest.raises(ParamValidationError):
        client.upload_part_copy()  # ty: ignore[missing-argument]


def test_download_requires_bucket_before_opening_file(mocker: MockerFixture) -> None:
    storage = AwsStorageMgmt()
    storage.bucket = None
    open_file = mocker.patch("pathlib.Path.open")
    with pytest.raises(ValueError, match="Bucket not configured"):
        storage.download_standard("example")
    open_file.assert_not_called()


def test_unsupported_storage_class_does_not_restore(mocker: MockerFixture) -> None:
    storage = AwsStorageMgmt()
    storage.bucket = "example"
    restore = mocker.spy(storage, "restore_from_glacier")
    with Stubber(storage.s3_client) as stubber:
        stubber.add_response("head_object", {"StorageClass": "STANDARD_IA"})
        assert storage.download("example") is False
    restore.assert_not_called()


@pytest.mark.parametrize("prefix", ["archive/films", "archive/films/"])
def test_upload_uses_archive_name_under_prefix(
    tmp_path: Path, mocker: MockerFixture, prefix: str
) -> None:
    storage = AwsStorageMgmt()
    storage.bucket = "example"
    storage.object_prefix = prefix
    upload = mocker.patch.object(storage.s3_client, "upload_fileobj")
    archive = tmp_path / "coast.mp4.tar.gz"
    archive.write_bytes(b"test")
    assert storage.upload_file(archive)
    upload.assert_called_once_with(
        mocker.ANY, "example", "archive/films/coast.mp4.tar.gz"
    )
