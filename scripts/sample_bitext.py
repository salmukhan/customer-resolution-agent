import pandas as pd

df = pd.read_csv("data/raw/bitext.csv")
sample = df.groupby("intent").sample(n=11, random_state=42)
print(len(sample), sample["intent"].nunique())
sample[["instruction", "category", "intent"]].to_json(
    "data/bitext_sample.jsonl", orient="records", lines=True
)
