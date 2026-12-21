import os, glob, pandas as pd

for f in sorted(glob.glob("*.csv")):
    df = pd.read_csv(f, nrows=3)
    print(f"\n=== {f} ===")
    print("Columns:", list(df.columns))
    print(df.head(2).to_string(index=False))
