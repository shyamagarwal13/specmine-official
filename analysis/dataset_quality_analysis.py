import pandas as pd

specs = pd.read_parquet("data/spec_files.parquet")
features = pd.read_parquet("data/spec_content_features.parquet")

df = specs.merge(features, on="file_url_sha16")

df = df[df["n_words"] > 0].copy()

total = len(df)

print("Total nonempty specifications:", total)

# 1. Duplicate specifications
hashes = df["file_content_sha"].dropna()

duplicates = hashes.duplicated().sum()
duplicate_members = hashes.duplicated(keep=False).sum()

print("\nDUPLICATE SPECIFICATIONS")
print("Specifications with content hashes:", len(hashes))
print("Unique content hashes:", hashes.nunique())
print("Redundant copies:", duplicates)
print("Files belonging to duplicate groups:", duplicate_members)
print("Redundant copy percentage:", 
      round(100 * duplicates / len(hashes), 2))

# 2. Unfilled placeholders
print("\nUNFILLED PLACEHOLDERS")

print(df["has_unfilled_placeholder"].value_counts(dropna=False))

print("\nPlaceholder rate by tool:")

placeholder_stats = df.groupby("spec_tool").agg(
    total_specs=("file_url_sha16", "count"),
    placeholder_count=("has_unfilled_placeholder", "sum"),
    placeholder_rate=("has_unfilled_placeholder", "mean")
)

print(placeholder_stats.to_string())

# 3. Template repositories
print("\nTEMPLATE REPOSITORIES")

if "repo_is_template" in df.columns:
    print(df["repo_is_template"].value_counts(dropna=False))
else:
    print("Template metadata requires a repository-level join.")

# Save results
placeholder_stats.to_csv("results/placeholder_analysis.csv")

df[df["file_content_sha"].notna() &
   df["file_content_sha"].duplicated(keep=False)].to_csv(
    "results/duplicate_specs.csv", index=False
)

df[df["has_unfilled_placeholder"] == 1].to_csv(
    "results/placeholder_specs.csv", index=False
)