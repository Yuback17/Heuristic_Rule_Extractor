import csv
from pathlib import Path
import pyarrow.parquet as pq

INPUT_PARQUET = Path("chess_games_uci.parquet")
OUTPUT_CSV = Path("chess_games_uci.csv")

table = pq.read_table(INPUT_PARQUET)
data = table.to_pydict()
num_rows = table.num_rows

with OUTPUT_CSV.open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f, delimiter=",", quotechar='"', quoting=csv.QUOTE_MINIMAL)
    writer.writerow(["winner", "end_type", "moves_uci"])

    for i in range(num_rows):
        winner = data["winner"][i]
        end_type = data["end_type"][i]
        moves = data["moves_uci"][i]

        row = [
            winner if winner is not None else "draw",
            end_type if end_type is not None else "",
            " ".join(moves) if isinstance(moves, list) else (moves or ""),
        ]
        writer.writerow(row)

print(f"Done. Saved {num_rows:,} rows to {OUTPUT_CSV.resolve()}")