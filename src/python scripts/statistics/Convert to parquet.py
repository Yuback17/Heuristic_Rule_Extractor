import json
from pathlib import Path
import pyarrow as pa
import pyarrow.parquet as pq

INPUT_JSONL = Path("chess_games_500k.jsonl")
OUTPUT_PARQUET = Path("chess_games_uci.parquet")

KEEP_COLUMNS = [
    "winner",
    "end_type",
    "moves_uci",
]

BATCH_SIZE = 50_000
writer = None
batch = []

with INPUT_JSONL.open("r", encoding="utf-8") as f:
    for i, line in enumerate(f, start=1):
        record = json.loads(line)
        batch.append({col: record.get(col) for col in KEEP_COLUMNS})

        if len(batch) >= BATCH_SIZE:
            table = pa.Table.from_pylist(batch)
            if writer is None:
                writer = pq.ParquetWriter(
                    OUTPUT_PARQUET, table.schema, compression="zstd"
                )
            writer.write_table(table)
            batch.clear()
            print(f"Processed {i:,} rows...")

if batch:
    table = pa.Table.from_pylist(batch)
    if writer is None:
        writer = pq.ParquetWriter(OUTPUT_PARQUET, table.schema, compression="zstd")
    writer.write_table(table)

if writer is not None:
    writer.close()

print(f"Done. Saved to {OUTPUT_PARQUET.resolve()}")