import os
from datetime import datetime, timedelta, timezone
from typing import Iterable, List, Optional

import pandas as pd
import pyarrow.dataset as ds
import s3fs


def _fs() -> s3fs.S3FileSystem:
    return s3fs.S3FileSystem(
        anon=False,
        client_kwargs={
            "region_name": os.getenv("AWS_REGION", None)
        },
    )


def _extract_ts_from_key(key: str) -> Optional[datetime]:
    import re
    m = re.search(r"(\d{4}-\d{2}-\d{2})[_T](\d{2})(?:-(\d{2})-(\d{2}))?", key)
    if not m:
        return None
    yyyy_mm_dd = m.group(1)
    hh = int(m.group(2))
    mm = int(m.group(3) or 0)
    ss = int(m.group(4) or 0)
    try:
        return datetime.fromisoformat(f"{yyyy_mm_dd}T{hh:02d}:{mm:02d}:{ss:02d}").replace(tzinfo=timezone.utc)
    except Exception:
        return None


def list_objects(
    bucket: str,
    prefix: str,
    suffix: Optional[str] = None,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    max_keys: Optional[int] = None,
) -> List[str]:
    fs = _fs()
    full_prefix = f"{bucket}/{prefix}".rstrip("/")
    try:
        entries = fs.ls(full_prefix, detail=False)
    except FileNotFoundError:
        return []

    keys: List[str] = []
    for key in entries:
        if suffix and not key.endswith(suffix):
            continue
        if start or end:
            ts = _extract_ts_from_key(key)
            if ts:
                if start and ts < start:
                    continue
                if end and ts > end:
                    continue
        keys.append(key)
        if max_keys and len(keys) >= max_keys:
            break
    return keys


def read_parquet_keys(keys: Iterable[str]) -> pd.DataFrame:
    uris = [f"s3://{k}" if not str(k).startswith("s3://") else str(k) for k in keys]
    if not uris:
        return pd.DataFrame()
    dataset = ds.dataset(uris, format="parquet", filesystem=_fs())
    table = dataset.to_table()
    return table.to_pandas()


def read_parquet_time_range(
    bucket: str,
    prefix: str,
    hours: int,
    suffix: str = ".parquet",
    now: Optional[datetime] = None,
    max_files: Optional[int] = None,
) -> pd.DataFrame:
    now = now or datetime.now(timezone.utc)
    start = now - timedelta(hours=hours)
    keys = list_objects(bucket, prefix, suffix=suffix, start=start, end=now)
    # newest first then cap
    keys = sorted(keys, reverse=True)
    if max_files:
        keys = keys[:max_files]
    # return in chronological order
    return read_parquet_keys(reversed(keys))


def read_csv_s3(bucket: str, key: str) -> pd.DataFrame:
    fs = _fs()
    with fs.open(f"{bucket}/{key}", "rb") as f:
        return pd.read_csv(f)


