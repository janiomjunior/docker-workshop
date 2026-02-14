import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from google.cloud import storage
from google.api_core.exceptions import NotFound, Forbidden

# =========================
# CONFIG
# =========================
BUCKET_NAME = "kestra-zoomcamp-janio-demo"
PROJECT_ID = "project-764327a3-812c-442b-870"

TAXI_TYPES = ["yellow", "green"]      # <-- downloads BOTH
YEARS = [2019, 2020]
MONTHS = list(range(1, 13))           # 1..12
DOWNLOAD_DIR = "."
MAX_WORKERS = 4

# If you authenticated through the GCP SDK you can set this to None
CREDENTIALS_FILE = "/home/janiomjr/projects/docker-zoomcamp/docker-workshop/gcp/dbt-bigquery-service-account.json"

CHUNK_SIZE = 8 * 1024 * 1024


# =========================
# CLIENT
# =========================
if CREDENTIALS_FILE:
    storage_client = storage.Client.from_service_account_json(CREDENTIALS_FILE)
else:
    storage_client = storage.Client(project=PROJECT_ID)

os.makedirs(DOWNLOAD_DIR, exist_ok=True)


# =========================
# HELPERS
# =========================
def create_bucket(bucket_name: str):
    try:
        bucket = storage_client.get_bucket(bucket_name)

        accessible_ids = [b.id for b in storage_client.list_buckets()]
        if bucket_name not in accessible_ids:
            print(f"Bucket '{bucket_name}' exists but is not accessible / not in your project.")
            sys.exit(1)

        return bucket

    except NotFound:
        bucket = storage_client.create_bucket(bucket_name)
        print(f"Created bucket '{bucket_name}'")
        return bucket

    except Forbidden:
        print(f"Bucket '{bucket_name}' exists but is not accessible (name likely taken).")
        sys.exit(1)


def make_url(taxi_type: str, year: int, month: int) -> str:
    mm = f"{month:02d}"
    filename = f"{taxi_type}_tripdata_{year}-{mm}.csv.gz"
    base_url = f"https://github.com/DataTalksClub/nyc-tlc-data/releases/download/{taxi_type}"
    return f"{base_url}/{filename}"


def download_file(url: str) -> str | None:
    filename = os.path.basename(url)
    file_path = os.path.join(DOWNLOAD_DIR, filename)
    try:
        print(f"Downloading {url} ...")
        urllib.request.urlretrieve(url, file_path)
        print(f"Downloaded: {file_path}")
        return file_path
    except Exception as e:
        print(f"Failed to download {url}: {e}")
        return None


def verify_gcs_upload(bucket, blob_name: str) -> bool:
    return storage.Blob(bucket=bucket, name=blob_name).exists(storage_client)


def upload_to_gcs(bucket, file_path: str, max_retries: int = 3) -> str | None:
    blob_name = os.path.basename(file_path)
    blob = bucket.blob(blob_name)
    blob.chunk_size = CHUNK_SIZE

    for attempt in range(max_retries):
        try:
            print(f"Uploading {file_path} to gs://{BUCKET_NAME}/{blob_name} (Attempt {attempt + 1}) ...")
            blob.upload_from_filename(file_path)

            if verify_gcs_upload(bucket, blob_name):
                uri = f"gs://{BUCKET_NAME}/{blob_name}"
                print(f"Uploaded + verified: {uri}")
                return uri

            print("Verification failed, retrying...")
        except Exception as e:
            print(f"Failed upload: {e}")

        time.sleep(5)

    print(f"Giving up on {file_path} after {max_retries} attempts.")
    return None


# =========================
# MAIN
# =========================
if __name__ == "__main__":
    bucket = create_bucket(BUCKET_NAME)

    urls = [
        make_url(taxi_type, y, m)
        for taxi_type in TAXI_TYPES
        for y in YEARS
        for m in MONTHS
    ]

    # 1) download
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        file_paths = list(executor.map(download_file, urls))
    file_paths = [p for p in file_paths if p]

    # 2) upload
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        gcs_uris = list(executor.map(lambda fp: upload_to_gcs(bucket, fp), file_paths))

    uploaded = [u for u in gcs_uris if u]
    print(f"Done. Uploaded {len(uploaded)} files to gs://{BUCKET_NAME}/")
