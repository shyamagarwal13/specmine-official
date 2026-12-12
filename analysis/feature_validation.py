import pandas as pd
import gzip
import json
from pathlib import Path

# 1. Load metadata and detected features
data_dir = Path("data")
results_dir = Path("results")
results_dir.mkdir(exist_ok=True)

specs = pd.read_parquet(data_dir / "spec_files.parquet")
features = pd.read_parquet(
    data_dir / "spec_content_features.parquet"
)

# 2. Join the two datasets
df = specs.merge(
    features,
    on="file_url_sha16",
    how="inner",
    validate="one_to_one"
)

# Use the same nonempty specification filter as RQ1
df = df[df["n_words"].notna() & (df["n_words"] > 0)]
df = df.dropna(subset=[
    "has_requirements",
    "has_acceptance_criteria"
])

# 3. Randomly select 10 specs from each combination
samples = []

for labels, group in df.groupby([
    "has_requirements",
    "has_acceptance_criteria"
]):
    sample = group.sample(
        n=min(10, len(group)),
        random_state=42
    )
    samples.append(sample)

sample_df = pd.concat(samples, ignore_index=True)

# 4. Retrieve the original specification text
selected_ids = set(sample_df["file_url_sha16"])
contents = {}

with gzip.open("specs.jsonl.gz", "rt", encoding="utf-8") as f:
    for line in f:
        record = json.loads(line)

        if record["file_url_sha16"] in selected_ids:
            contents[record["file_url_sha16"]] = record["content"]

sample_df["content"] = sample_df["file_url_sha16"].map(contents)

# 5. Prepare the manual validation dataset
sample_df = sample_df[[
    "file_url_sha16",
    "repo_name",
    "file_path",
    "spec_tool",
    "has_requirements",
    "has_acceptance_criteria",
    "content"
]].copy()

sample_df.insert(0, "sample_id", range(1, len(sample_df) + 1))

# Separate automated labels to avoid influencing manual judgments
sample_df[[
    "sample_id",
    "has_requirements",
    "has_acceptance_criteria"
]].to_csv(
    results_dir / "validation_automated_labels.csv",
    index=False
)

sample_df = sample_df.drop(columns=[
    "has_requirements",
    "has_acceptance_criteria"
])

# Columns to fill in manually
sample_df["manual_requirements"] = ""
sample_df["manual_acceptance_criteria"] = ""
sample_df["notes"] = ""

# 6. Save the manual validation sample
sample_df.to_csv(
    results_dir / "manual_validation.csv",
    index=False,
    encoding="utf-8-sig"
)

print("Specifications sampled:", len(sample_df))
print("Missing content:", sample_df["content"].isna().sum())

print("\nSample distribution by tool:")
print(sample_df["spec_tool"].value_counts())

print("\nManual validation sample saved!")