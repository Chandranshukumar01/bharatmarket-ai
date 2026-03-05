#!/usr/bin/env python3
"""Automated backup script for BharatMarket AI.

Backs up PostgreSQL database and uploads to S3.
Supports both local file backup and S3 storage.
"""

import asyncio
import gzip
import logging
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


class BackupManager:
    """Manages database backups to local storage or S3."""

    def __init__(self):
        self.database_url = os.getenv("DATABASE_URL")
        self.s3_bucket = os.getenv("BACKUP_S3_BUCKET", "bharatmarket-backups")
        self.backup_dir = Path(os.getenv("BACKUP_DIR", "./backups"))
        self.retention_days = int(os.getenv("BACKUP_RETENTION_DAYS", "7"))
        
        # Cloudflare R2 / S3-compatible settings
        self.endpoint_url = os.getenv("R2_ENDPOINT_URL")
        self.access_key = os.getenv("R2_ACCESS_KEY_ID")
        self.secret_key = os.getenv("R2_SECRET_ACCESS_KEY")

    async def backup_postgresql(self) -> Path:
        """Create PostgreSQL backup dump."""
        if not self.database_url:
            raise ValueError("DATABASE_URL not set")

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"bharatmarket_backup_{timestamp}.sql"
        compressed_file = self.backup_dir / f"{filename}.gz"

        # Ensure backup directory exists
        self.backup_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"Starting PostgreSQL backup: {filename}")

        # Create uncompressed dump
        dump_cmd = [
            "pg_dump",
            "--dbname", self.database_url,
            "--format", "plain",
            "--verbose",
        ]

        # Run pg_dump and compress in one pipeline
        try:
            # Start pg_dump process
            dump_process = await asyncio.create_subprocess_exec(
                *dump_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            # Open compressed output file
            with gzip.open(compressed_file, "wb") as f:
                # Stream data from pg_dump to gzip
                while True:
                    chunk = await dump_process.stdout.read(8192)
                    if not chunk:
                        break
                    f.write(chunk)

            # Wait for pg_dump to complete
            stdout, stderr = await dump_process.communicate()

            if dump_process.returncode != 0:
                raise RuntimeError(f"pg_dump failed: {stderr.decode()}")

            logger.info(f"✅ Backup complete: {compressed_file}")
            logger.info(f"   Size: {compressed_file.stat().st_size / 1024 / 1024:.2f} MB")

            return compressed_file

        except Exception as e:
            # Clean up partial backup
            if compressed_file.exists():
                compressed_file.unlink()
            raise

    def upload_to_s3(self, local_file: Path) -> str:
        """Upload backup to S3."""
        try:
            import boto3
            from botocore.exceptions import ClientError

            s3 = boto3.client(
                "s3",
                endpoint_url=self.endpoint_url,
                aws_access_key_id=self.access_key,
                aws_secret_access_key=self.secret_key
            )
            s3_key = f"database/{local_file.name}"

            logger.info(f"Uploading to storage: {self.s3_bucket}/{s3_key}")

            s3.upload_file(
                str(local_file),
                self.s3_bucket,
                s3_key,
                ExtraArgs={
                    "ServerSideEncryption": "AES256",
                    "StorageClass": "STANDARD_IA",  # Infrequent access
                },
            )

            logger.info(f"✅ S3 upload complete: {s3_key}")
            return f"s3://{self.s3_bucket}/{s3_key}"

        except ImportError:
            logger.warning("boto3 not installed, skipping S3 upload")
            return ""
        except Exception as e:
            logger.error(f"S3 upload failed: {e}")
            return ""

    def cleanup_old_backups(self):
        """Remove backups older than retention period."""
        if not self.backup_dir.exists():
            return

        cutoff = datetime.now().timestamp() - (self.retention_days * 24 * 60 * 60)
        removed = 0

        for backup_file in self.backup_dir.glob("*.sql.gz"):
            if backup_file.stat().st_mtime < cutoff:
                backup_file.unlink()
                removed += 1
                logger.info(f"Removed old backup: {backup_file.name}")

        if removed:
            logger.info(f"Cleaned up {removed} old backup(s)")

    async def run_backup(self) -> dict:
        """Run complete backup workflow."""
        results = {
            "timestamp": datetime.now().isoformat(),
            "local_backup": None,
            "s3_location": None,
            "size_mb": 0,
            "status": "success",
        }

        try:
            # Create backup
            backup_file = await self.backup_postgresql()
            results["local_backup"] = str(backup_file)
            results["size_mb"] = round(backup_file.stat().st_size / 1024 / 1024, 2)

            # Upload to S3
            s3_location = self.upload_to_s3(backup_file)
            if s3_location:
                results["s3_location"] = s3_location

            # Cleanup old backups
            self.cleanup_old_backups()

        except Exception as e:
            results["status"] = "failed"
            results["error"] = str(e)
            logger.error(f"Backup failed: {e}")
            raise

        return results


async def main():
    """Main entry point for backup script."""
    backup_manager = BackupManager()

    try:
        results = await backup_manager.run_backup()
        logger.info(f"Backup complete: {results}")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Backup failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
