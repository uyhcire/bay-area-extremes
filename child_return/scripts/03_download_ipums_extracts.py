#!/usr/bin/env python3
"""Download finished IPUMS extracts (ids in extract_ids.json) and convert to parquet."""
import json, os, sys
from pathlib import Path
import pandas as pd
import pyarrow as pa, pyarrow.parquet as pq_mod
from ipumspy import IpumsApiClient, readers

OUT = Path("data/raw/child_return")
ids = json.loads((OUT / "extract_ids.json").read_text())
client = IpumsApiClient(os.environ["IPUMS_API_KEY"])
for name in sys.argv[1:] or list(ids):
    e = ids[name]; d = OUT / f"ipums_{name}"; d.mkdir(exist_ok=True)
    if not list(d.glob("*.dat.gz")):
        client.wait_for_extract(e["id"], collection=e["collection"])
        client.download_extract(e["id"], e["collection"], download_dir=d)
    ddi = readers.read_ipums_ddi(next(d.glob("*.xml")))
    pq = d / f"{name}.parquet"
    if not pq.exists():
        # stream chunks to parquet (a 14M-row ACS extract does not fit in memory as one frame)
        tmp = pq.with_suffix(".tmp"); writer = None; n = 0
        for c in readers.read_microdata_chunked(ddi, next(d.glob("*.dat.gz")), chunksize=1_000_000):
            t = pa.Table.from_pandas(c.astype("float64"), preserve_index=False)
            writer = writer or pq_mod.ParquetWriter(tmp, t.schema)
            writer.write_table(t); n += len(c)
        writer.close(); tmp.rename(pq)
        print(name, n, flush=True)
