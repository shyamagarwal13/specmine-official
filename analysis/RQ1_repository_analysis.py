import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path
from scipy.stats import kruskal, mannwhitneyu
from itertools import combinations
from statsmodels.stats.multitest import multipletests

data_dir = Path("data")
results_dir = Path("results")

# 1. Load data
specs = pd.read_parquet(
    data_dir / "spec_files.parquet"
)

features = pd.read_parquet(
    data_dir / "spec_content_features.parquet"
)

df = specs.merge(
    features,
    on="file_url_sha16",
    how="inner",
    validate="one_to_one"
)

df = df[df["n_words"].notna()].copy()
df = df[df["n_words"] > 0].copy()

# 2. Calculate median length per repository and tool
repo_stats = df.groupby(
    ["spec_tool", "repo_id"]
).agg(
    median_words=("n_words", "median"),
    specifications=("n_words", "count")
).reset_index()

# 3. Select categories with sufficient data
tool_counts = df.groupby("spec_tool").size()

repo_counts = repo_stats.groupby(
    "spec_tool"
)["repo_id"].nunique()

selected_tools = [
    tool for tool in repo_counts.index
    if repo_counts[tool] >= 10
    and tool_counts[tool] >= 100
]

repo_df = repo_stats[
    repo_stats["spec_tool"].isin(selected_tools)
].copy()

print("=== REPOSITORY-LEVEL SENSITIVITY ANALYSIS ===")
print("Selected tools:", selected_tools)

# Check whether repositories appear in multiple categories
overlap = repo_df.groupby("repo_id")[
    "spec_tool"
].nunique()

print(
    "Repositories appearing in multiple selected categories:",
    (overlap > 1).sum()
)

# Use repositories belonging to only one selected category
# to avoid treating the same repository as independent twice.
unique_repos = overlap[overlap == 1].index

repo_df = repo_df[
    repo_df["repo_id"].isin(unique_repos)
].copy()

# Recheck repository counts after filtering
remaining_counts = repo_df.groupby(
    "spec_tool"
)["repo_id"].nunique()

selected_tools = remaining_counts[
    remaining_counts >= 10
].index.tolist()

repo_df = repo_df[
    repo_df["spec_tool"].isin(selected_tools)
].copy()

print("\n=== REPOSITORY SUMMARY ===")

summary = repo_df.groupby("spec_tool").agg(
    repositories=("repo_id", "nunique"),
    median_repo_words=("median_words", "median")
)

print(summary.to_string())

summary.to_csv(
    results_dir / "rq1_repo_sensitivity_summary.csv"
)

if len(selected_tools) < 2:
    raise SystemExit(
        "Not enough independent repository groups for testing."
    )

# 4. Repository-level Kruskal-Wallis test
groups = [
    repo_df.loc[
        repo_df["spec_tool"] == tool,
        "median_words"
    ].to_numpy()
    for tool in selected_tools
]

h, p = kruskal(*groups)

print("\n=== REPOSITORY-LEVEL KRUSKAL-WALLIS ===")
print("H statistic:", h)
print("p-value:", p)

pd.DataFrame([{
    "test": "Kruskal-Wallis",
    "h_statistic": h,
    "p_value": p,
    "repositories": len(repo_df),
    "tool_categories": len(selected_tools)
}]).to_csv(
    results_dir / "rq1_repo_statistical_test.csv",
    index=False
)

# 5. Pairwise comparisons
results = []

for tool_a, tool_b in combinations(selected_tools, 2):

    a = repo_df.loc[
        repo_df["spec_tool"] == tool_a,
        "median_words"
    ]

    b = repo_df.loc[
        repo_df["spec_tool"] == tool_b,
        "median_words"
    ]

    u, p = mannwhitneyu(
        a, b,
        alternative="two-sided"
    )

    delta = 2 * u / (len(a) * len(b)) - 1

    results.append({
        "tool_a": tool_a,
        "tool_b": tool_b,
        "p_value": p,
        "cliffs_delta": delta
    })

pairwise = pd.DataFrame(results)

pairwise["adjusted_p_value"] = multipletests(
    pairwise["p_value"],
    method="holm"
)[1]

pairwise["significant"] = (
    pairwise["adjusted_p_value"] < 0.05
)

print("\n=== REPOSITORY-LEVEL PAIRWISE COMPARISONS ===")
print(pairwise.round(4).to_string(index=False))

pairwise.to_csv(
    results_dir / "rq1_repo_pairwise.csv",
    index=False
)

# 6. Generate graph
summary = summary.sort_values("median_repo_words")

plt.figure(figsize=(9, 5))

plt.barh(
    summary.index,
    summary["median_repo_words"]
)

plt.xlabel("Median Repository Specification Length (Words)")
plt.title("Specification Length: Repository-Level Comparison")
plt.tight_layout()

plt.savefig(
    results_dir / "rq1_repo_sensitivity.png",
    dpi=200
)

plt.close()

print("\nRepository-level analysis complete!")