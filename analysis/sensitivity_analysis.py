import pandas as pd

specs = pd.read_parquet("data/spec_files.parquet")
features = pd.read_parquet("data/spec_content_features.parquet")

df = specs.merge(features, on="file_url_sha16")
df = df[df["n_words"] > 0].copy()

# 1. Sensitivity analysis

deduplicated = df.drop_duplicates(subset="file_content_sha")

no_placeholders = df[df["has_unfilled_placeholder"] == 0]

cleaned = no_placeholders.drop_duplicates(
    subset="file_content_sha"
)

datasets = {
    "Original": df,
    "Deduplicated": deduplicated,
    "Without placeholders": no_placeholders,
    "Both filters": cleaned
}

results = []

for name, data in datasets.items():
    results.append({
        "dataset": name,
        "total_specs": len(data),
        "requirements_rate": data["has_requirements"].mean() * 100,
        "acceptance_rate": data["has_acceptance_criteria"].mean() * 100,
        "mean_words": data["n_words"].mean(),
        "median_words": data["n_words"].median()
    })

sensitivity = pd.DataFrame(results)

print("\nSENSITIVITY ANALYSIS")
print(sensitivity.round(2).to_string(index=False))

sensitivity.to_csv(
    "results/sensitivity_analysis.csv", index=False
)

# 2. SDD tool imbalance

tool_stats = df.groupby("spec_tool").agg(
    total_specs=("file_url_sha16", "count"),
    requirements_rate=("has_requirements", "mean"),
    acceptance_rate=("has_acceptance_criteria", "mean")
)

tool_stats["dataset_share"] = (
    tool_stats["total_specs"] / len(df) * 100
)

tool_stats["requirements_rate"] *= 100
tool_stats["acceptance_rate"] *= 100

tool_stats = tool_stats.sort_values(
    "total_specs", ascending=False
)

print("\nSDD TOOL DISTRIBUTION")
print(tool_stats.round(2).to_string())

print("\nTop 3 categories' combined dataset share:")
print(round(tool_stats["dataset_share"].head(3).sum(), 2))

print("\nFILE-WEIGHTED VS CATEGORY-WEIGHTED RESULTS")

for feature in ["requirements_rate", "acceptance_rate"]:
    weighted = (
        tool_stats[feature] * tool_stats["total_specs"]
    ).sum() / tool_stats["total_specs"].sum()

    unweighted = tool_stats[feature].mean()

    print(f"\n{feature}")
    print(f"File-weighted: {weighted:.2f}%")
    print(f"Category-weighted: {unweighted:.2f}%")

tool_stats.to_csv("results/tool_imbalance_analysis.csv")