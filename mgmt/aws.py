from __future__ import annotations

import logging
import os
from pathlib import Path
from time import sleep
from typing import TYPE_CHECKING

import boto3
from botocore.exceptions import ClientError

from mgmt.config import Config
from mgmt.files import FileManager
from mgmt.utils import get_restore_status_short

if TYPE_CHECKING:
    from mypy_boto3_s3.literals import TierType
    from mypy_boto3_s3.service_resource import ObjectSummary
    from mypy_boto3_s3.type_defs import (
        HeadObjectOutputTypeDef,
        RestoreObjectOutputTypeDef,
    )


class AwsStorageMgmt:
    def __init__(self, logger: logging.Logger | None = None) -> None:
        """Initialize the AWS Storage Management class.

        Args:
            logger: Optional logger instance. If None, uses module-level logger.
                   Allows dependency injection for testing.
        """
        self.logger = logger or logging.getLogger(__name__)
        self.s3_resource = boto3.resource("s3")
        self.s3_client = boto3.client("s3")
        # Pass logger to Config so they share the same logger
        self.config = Config(logger=self.logger)
        self.file_mgmt: FileManager | None = None
        self.bucket: str | None = None
        self.load_config_file()

    def load_config_file(self) -> None:
        """Load configuration file and set up AWS storage parameters."""
        if self.config.check_exists():
            self.configs = self.config.get_configs()
            if self.configs:
                self.bucket = self.configs.get("MGMT_BUCKET")
                self.object_prefix = self.configs.get("MGMT_OBJECT_PREFIX")
                self.local_dir = self.configs.get("MGMT_LOCAL_DIR")
                self.completed_dir = self.configs.get("MGMT_COMPLETED_DIR")
                if self.local_dir:
                    self.file_mgmt = FileManager(self.local_dir, logger=self.logger)
                else:
                    self.file_mgmt = None
            else:
                self.bucket = None
                self.object_prefix = None
                self.local_dir = None
                self.completed_dir = None
                self.file_mgmt = None
        else:
            self.logger.debug(
                "Config file not found. Please run `mgmt config` to set up the configuration."
            )
            self.completed_dir = None

    def _require_bucket(self) -> str:
        if not self.bucket:
            self.logger.error("Bucket not configured")
            raise ValueError(
                "Bucket not configured. Please run 'mgmt config' to set up configuration."
            )
        return self.bucket

    def upload_file(self, file_name: str | Path) -> bool:
        """Upload a file to S3"""
        self.logger.debug("upload_file")
        bucket = self._require_bucket()
        file_name_str = str(file_name)
        object_name = file_name_str.split("/")[-1]
        if self.object_prefix:
            object_name = os.path.join(self.object_prefix, object_name)

        self.logger.info(f"File Upload: {file_name}")
        self.logger.info(f"S3 Location: {bucket}/{object_name}")
        try:
            with open(file_name_str, "rb") as data:
                self.s3_client.upload_fileobj(data, bucket, object_name)
        except ClientError as e:
            self.logger.error(str(e))
            return False
        return True

    def download_standard(
        self, object_name: str, bucket_name: str | None = None
    ) -> bool:
        """Download a file from S3 using standard storage"""
        if not bucket_name:
            bucket_name = self._require_bucket()
        print(f"Downloading `{object_name}` from `{bucket_name}`...")
        self.logger.info(f"Downloading `{object_name}` from `{bucket_name}`")
        file_name = object_name.split("/")[-1]
        try:
            with open(file_name, "wb") as data:
                self.s3_client.download_fileobj(bucket_name, object_name, data)
            print(f"Download complete: {file_name}")
            return True
        except ClientError as e:
            print(f"Error downloading file: {str(e)}")
            self.logger.error(f"-- ClientError -- {str(e)}")
            if os.path.exists(file_name):
                os.remove(file_name)
            return False

    def get_bucket_objs(self, bucket_name: str | None = None) -> list[ObjectSummary]:
        """Get all objects from a bucket"""
        if not bucket_name:
            bucket_name = self._require_bucket()
        self.logger.debug(f"bucket = {bucket_name}")
        my_bucket = self.s3_resource.Bucket(bucket_name)
        self.logger.debug(my_bucket)
        return list(my_bucket.objects.all())

    def get_bucket_obj_keys(self) -> list[str]:
        """Get all object keys from the configured bucket"""
        return [obj.key for obj in self.get_bucket_objs()]

    def get_obj_head(self, object_name: str) -> HeadObjectOutputTypeDef:
        """Get object metadata from S3"""
        response = self.s3_client.head_object(
            Bucket=self._require_bucket(),
            Key=object_name,
        )
        self.obj_head = response
        return response

    def get_obj_restore_status(self, object_name: str) -> str:
        """Get the restore status of an object"""
        self.get_obj_head(object_name)
        try:
            restore_status = self.obj_head.get("Restore")
            self.logger.debug(restore_status)
            status = get_restore_status_short(restore_status)
        except Exception as e:
            status = str(e)
        self.logger.debug(status)
        return status

    def restore_from_glacier(
        self, object_name: str, restore_tier: TierType
    ) -> RestoreObjectOutputTypeDef:
        """Restore an object from Glacier storage"""
        response = self.s3_client.restore_object(
            Bucket=self._require_bucket(),
            Key=object_name,
            RestoreRequest={
                "Days": 10,
                "GlacierJobParameters": {
                    "Tier": restore_tier,
                },
            },
        )
        return response

    def download(self, object_name: str) -> bool | None:
        """Download an object from S3, handling different storage classes"""
        self.logger.debug("download")
        self.get_obj_head(object_name)
        try:
            tier = self.obj_head.get("StorageClass", "STANDARD")
            restore_status = self.obj_head.get("Restore", "None")
            if (tier == "STANDARD") or (
                "ongoing-request" in restore_status and "false" in restore_status
            ):
                return self.download_standard(object_name=object_name)
            elif "ongoing-request" in restore_status and "true" in restore_status:
                print("Restore already in progress. Please wait and try again later.")
                self.logger.info("RestoreAlreadyInProgress")
                return None
            elif tier == "DEEP_ARCHIVE":
                restore_tier = "Standard"
            elif tier == "GLACIER":
                restore_tier = "Expedited"
            else:
                self.logger.error(f"Unsupported storage class: {tier}")
                return False
        except KeyError as e:
            self.logger.error(
                f"KeyError: {str(e)}, object tier {tier} invalid OR restore in progress; restore status = {str(restore_status)}"
            )
            return None

        print(f"File is in {tier} storage. Initiating restore request...")
        self.logger.debug(f"restoring object from {tier}: {object_name}")
        self.restore_from_glacier(object_name=object_name, restore_tier=restore_tier)
        if tier == "GLACIER":
            print(
                "Waiting for file to be restored (this may take 1-5 minutes for Expedited restore)..."
            )
            restored = False
            check_count = 0
            max_checks = 20  # Maximum 20 checks = 10 minutes (20 * 30 seconds)
            while not restored and check_count < max_checks:
                check_count += 1
                sleep(30)
                print(
                    f"Checking restore status... (attempt {check_count}/{max_checks})"
                )
                self.logger.debug("checking...")
                status = self.get_obj_restore_status(object_name)
                if status == "incomplete":
                    pass
                elif status == "complete":
                    print("File restored successfully. Downloading...")
                    self.logger.debug("restored = True")
                    restored = True
                else:
                    print(f"Restore status: {status}. Unable to complete download.")
                    self.logger.debug(f"status: {status}, exiting...")
                    return None
            if not restored:
                print(
                    f"Restore is taking longer than expected. Maximum wait time reached ({max_checks * 30 / 60} minutes)."
                )
                print(
                    "The restore is still in progress. You can check status later using: mgmt status <filename>"
                )
                return None
            self.logger.debug("downloading restored file")
            return self.download_standard(object_name=object_name)
        else:
            print(
                f"File is in {tier} storage. Restore initiated - file will be available in 12-24 hours."
            )
            print("You can check status later using: mgmt status <filename>")
            self.logger.debug(
                f"object in {tier}, object will be restored in 12-24 hours"
            )
            return None

    def upload_target(self, target_path: str | Path) -> str:
        """Upload a target (file or directory) with gzip compression"""
        self.logger.debug(f"upload_target: {str(target_path)} gzip")
        target_path_obj = Path(target_path)
        if not self.file_mgmt:
            raise ValueError("File manager not initialized")
        self.logger.debug("gzip")
        file_created = self.file_mgmt.gzip_process(target_path_obj)
        if not self.upload_file(file_name=file_created):
            raise RuntimeError(f"Failed to upload {file_created}")
        return file_created

    def get_files(
        self, location: str
    ) -> list[str] | tuple[list[str], list[str]] | bool:
        """Get files from specified location"""
        if location == "local" and self.local_dir and self.file_mgmt:
            return self.file_mgmt.files_in_media_dir()
        elif location == "s3":
            return self.get_bucket_obj_keys()
        elif location == "global" and self.local_dir and self.file_mgmt:
            return self.file_mgmt.files_in_media_dir(), self.get_bucket_obj_keys()
        else:
            self.logger.error("invalid location")
            self.logger.error(str(self.local_dir or ""))
            return False

    def get_bucket_list(self) -> list[str]:
        """Get list of all S3 buckets"""
        response = self.s3_client.list_buckets()
        buckets = [bucket["Name"] for bucket in response["Buckets"]]
        return buckets

    def delete_file(self, filename: str) -> bool:
        """Delete a file from S3"""
        try:
            self.s3_client.delete_object(Bucket=self._require_bucket(), Key=filename)
            return True
        except ClientError as e:
            self.logger.error(f"Failed to delete {filename}: {e}")
            return False

    def move_to_completed(self, target_path: str | Path) -> Path | None:
        """Move a file or directory to the completed directory after successful upload.

        Args:
            target_path: Path to the file or directory to move

        Returns:
            Path to the new location in completed directory, or None if move failed or
            completed directory is not configured
        """
        target = Path(target_path)
        if not target.exists():
            self.logger.warning(f"Cannot move {target}: file does not exist")
            return None

        # Determine completed directory path
        if self.completed_dir:
            completed_path = Path(self.completed_dir).expanduser()
        else:
            # Default to ./completed in the current working directory
            completed_path = Path(".").resolve() / "completed"

        # Create completed directory if it doesn't exist
        try:
            completed_path.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self.logger.error(
                f"Failed to create completed directory {completed_path}: {e}"
            )
            return None

        # Determine destination path
        dest_path = completed_path / target.name

        # Handle name conflicts by appending a number
        if dest_path.exists():
            base_name = target.stem if target.is_file() else target.name
            extension = target.suffix if target.is_file() else ""
            counter = 1
            while dest_path.exists():
                if target.is_file():
                    new_name = f"{base_name}_{counter}{extension}"
                else:
                    new_name = f"{base_name}_{counter}"
                dest_path = completed_path / new_name
                counter += 1
            self.logger.info(f"Destination already exists, using: {dest_path.name}")

        # Move the file or directory
        try:
            target.rename(dest_path)
            self.logger.info(f"Moved {target.name} to completed directory: {dest_path}")
            return dest_path
        except OSError as e:
            self.logger.error(f"Failed to move {target} to {dest_path}: {e}")
            return None
