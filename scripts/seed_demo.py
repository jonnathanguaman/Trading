from pathlib import Path

Path("data/demo.csv").write_text(
    "timestamp,open,high,low,close,volume\n"
    "2026-08-20T13:30:00Z,100,101,99,100,100\n"
    "2026-08-20T13:31:00Z,100,102,99,101,100\n",
    encoding="utf-8",
)
print("created data/demo.csv")
