import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from google.cloud import storage
from google.api_core.exceptions import NotFound, Forbidden

# =========================
# CONFIG (UPLOAD TO GCS ONLY)
# =========================
BUCKET_NAME = "kestra-zoomcamp-janio-demo"
PROJECT_ID = "project-764327a3-812c-442b-870"

TAXI_TYPE = "fhv"
YEAR = 2019
MONTHS = list(range(1, 13))

DOWNLOAD_DIR = "./downloads"
MAX_DOWNLOAD_WORKERS = 4
MAX_UPLOAD_WORKERS = 1          # <-- sequential uploads so it never "looks frozen"
MAX_RETRIES = 3

CREDENTIALS_FILE = "/home/janiomjr/projects/docker-zoomcamp/docker-workshop/gcp/dbt-bigquery-service-account.json"
CHUNK_SIZE = 8 * 1024 * 1024

BASE_URL = f"https://github.com/DataTalksClub/nyc-tlc-data/releases/download/{TAXI_TYPE}"

# =========================
# CLIENT
# =========================
if CREDENTIALS_FILE:
    storage_client = storage.Client.from_service_account_json(CREDENTIALS_FILE)
else:
    storage_client = storage.Client(project=PROJECT_ID)

os.makedirs(DOWNLOAD_DIR, exist_ok=True)


def log(msg: str):
    print(msg, flush=True)  # <-- force immediate output


def create_bucket(bucket_name: str):
    try:
        bucket = storage_client.get_bucket(bucket_name)

        accessible_ids = [b.id for b in storage_client.list_buckets()]
        if bucket_name not in accessible_ids:
            log(f"Bucket '{bucket_name}' exists but is not accessible / not in your project.")
            sys.exit(1)

        return bucket

    except NotFound:
        bucket = storage_client.create_bucket(bucket_name)
        log(f"Created bucket '{bucket_name}'")
        return bucket

    except Forbidden:
        log(f"Bucket '{bucket_name}' exists but is not accessible (name likely taken).")
        sys.exit(1)


def make_url(year: int, month: int) -> str:
    mm = f"{month:02d}"
    filename = f"{TAXI_TYPE}_tripdata_{year}-{mm}.csv.gz"
    return f"{BASE_URL}/{filename}"


def download_file(url: str) -> str | None:
    filename = os.path.basename(url)
    file_path = os.path.join(DOWNLOAD_DIR, filename)
    try:
        log(f"Downloading {url} ...")
        urllib.request.urlretrieve(url, file_path)
        size_mb = os.path.getsize(file_path) / (1024 * 1024)
        log(f"Downloaded: {file_path} ({size_mb:.1f} MB)")
        return file_path
    except Exception as e:
        log(f"Failed to download {url}: {e}")
        return None


def verify_gcs_upload(bucket, blob_name: str) -> bool:
    return storage.Blob(bucket=bucket, name=blob_name).exists(storage_client)


def upload_to_gcs(bucket, file_path: str, max_retries: int = MAX_RETRIES) -> str | None:
    blob_name = os.path.basename(file_path)
    blob = bucket.blob(blob_name)
    blob.chunk_size = CHUNK_SIZE

    file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
    log(f"START upload {blob_name} ({file_size_mb:.1f} MB)")

    for attempt in range(max_retries):
        try:
            log(f"Uploading {blob_name} (Attempt {attempt + 1}/{max_retries}) ...")
            t0 = time.time()

            blob.upload_from_filename(file_path)  # can take a while

            elapsed = time.time() - t0
            if verify_gcs_upload(bucket, blob_name):
                uri = f"gs://{BUCKET_NAME}/{blob_name}"
                log(f"DONE upload {blob_name} in {elapsed:.1f}s -> {uri}")
                return uri

            log(f"Verification failed for {blob_name}, retrying...")

        except Exception as e:
            log(f"Failed upload {blob_name}: {e}")

        time.sleep(5)

    log(f"Giving up on {blob_name} after {max_retries} attempts.")
    return None


if __name__ == "__main__":
    bucket = create_bucket(BUCKET_NAME)

    urls = [make_url(YEAR, m) for m in MONTHS]

    # 1) download (parallel)
    with ThreadPoolExecutor(max_workers=MAX_DOWNLOAD_WORKERS) as executor:
        file_paths = list(executor.map(download_file, urls))
    file_paths = [p for p in file_paths if p]

    log(f"DOWNLOAD DONE: {len(file_paths)} files. Starting uploads...")

    # 2) upload (sequential)
    with ThreadPoolExecutor(max_workers=MAX_UPLOAD_WORKERS) as executor:
        gcs_uris = list(executor.map(lambda fp: upload_to_gcs(bucket, fp), file_paths))

    uploaded = [u for u in gcs_uris if u]
    log(f"Done. Uploaded {len(uploaded)} files to gs://{BUCKET_NAME}/")
