import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from pathlib import Path
from itertools import combinations
from scipy.stats import kruskal, mannwhitneyu, chi2_contingency
from statsmodels.stats.multitest import multipletests

# ==========================================
# 1. Load and prepare data
# ==========================================

data_dir = Path("data")
results_dir = Path("results")
results_dir.mkdir(exist_ok=True)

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

print("=== RQ1 FINAL ANALYSIS ===")
print("Total specifications:", len(df))
print("Repositories:", df["repo_id"].nunique())
print("SDD tools:", df["spec_tool"].nunique())


# ==========================================
# 2. Detailed descriptive statistics
# ==========================================

tool_stats = df.groupby("spec_tool").agg(
    specifications=("file_url_sha16", "count"),
    repositories=("repo_id", "nunique"),
    mean_words=("n_words", "mean"),
    median_words=("n_words", "median"),
    std_words=("n_words", "std"),
    q1_words=("n_words", lambda x: x.quantile(0.25)),
    q3_words=("n_words", lambda x: x.quantile(0.75)),
    median_headings=("n_headings", "median"),
    requirements_rate=("has_requirements", "mean"),
    acceptance_rate=("has_acceptance_criteria", "mean")
)

tool_stats = tool_stats.sort_values(
    "specifications", ascending=False
)

tool_stats["iqr_words"] = (
    tool_stats["q3_words"] - tool_stats["q1_words"]
)

tool_stats.to_csv(
    results_dir / "rq1_final_summary.csv"
)

print("\n=== DESCRIPTIVE STATISTICS ===")
print(tool_stats.head(10).round(3).to_string())


# ==========================================
# 3. Select tools for statistical comparison
# ==========================================

# Include categories with at least 100 specs
selected_tools = tool_stats[
    tool_stats["specifications"] >= 100
].index.tolist()

analysis_df = df[
    df["spec_tool"].isin(selected_tools)
].copy()

print("\n=== SELECTED TOOLS ===")
print(selected_tools)
print("Specifications included:", len(analysis_df))


# ==========================================
# 4. Kruskal-Wallis test
# ==========================================

groups = [
    analysis_df.loc[
        analysis_df["spec_tool"] == tool,
        "n_words"
    ].to_numpy()
    for tool in selected_tools
]

h_stat, p_value = kruskal(*groups)

n = len(analysis_df)
k = len(selected_tools)

epsilon_squared = max(
    0, (h_stat - k + 1) / (n - k)
)

print("\n=== KRUSKAL-WALLIS TEST ===")
print("H statistic:", h_stat)
print("p-value:", p_value)
print("Epsilon squared:", epsilon_squared)

test_results = [{
    "test": "Kruskal-Wallis",
    "feature": "Specification length",
    "statistic": h_stat,
    "p_value": p_value,
    "effect_size": epsilon_squared,
    "effect_size_type": "Epsilon squared"
}]


# ==========================================
# 5. Pairwise comparisons
# ==========================================

pairwise_results = []

for tool_a, tool_b in combinations(selected_tools, 2):

    a = analysis_df.loc[
        analysis_df["spec_tool"] == tool_a,
        "n_words"
    ].to_numpy()

    b = analysis_df.loc[
        analysis_df["spec_tool"] == tool_b,
        "n_words"
    ].to_numpy()

    u_stat, p = mannwhitneyu(
        a, b,
        alternative="two-sided",
        method="asymptotic"
    )

    # Cliff's delta calculated from U statistic
    delta = (2 * u_stat / (len(a) * len(b))) - 1

    abs_delta = abs(delta)

    if abs_delta < 0.147:
        magnitude = "Negligible"
    elif abs_delta < 0.33:
        magnitude = "Small"
    elif abs_delta < 0.474:
        magnitude = "Medium"
    else:
        magnitude = "Large"

    pairwise_results.append({
        "tool_a": tool_a,
        "tool_b": tool_b,
        "median_a": np.median(a),
        "median_b": np.median(b),
        "u_statistic": u_stat,
        "p_value": p,
        "cliffs_delta": delta,
        "effect_magnitude": magnitude
    })

pairwise_df = pd.DataFrame(pairwise_results)

# Correct for multiple comparisons
pairwise_df["adjusted_p_value"] = multipletests(
    pairwise_df["p_value"],
    method="holm"
)[1]

pairwise_df["significant"] = (
    pairwise_df["adjusted_p_value"] < 0.05
)

pairwise_df.to_csv(
    results_dir / "rq1_pairwise_comparisons.csv",
    index=False
)

print("\n=== PAIRWISE COMPARISONS ===")

print(
    pairwise_df.sort_values(
        "cliffs_delta",
        key=lambda x: x.abs(),
        ascending=False
    ).head(10).round(4).to_string(index=False)
)

print(
    "Significant comparisons:",
    pairwise_df["significant"].sum(),
    "out of",
    len(pairwise_df)
)


# ==========================================
# 6. Requirements and acceptance criteria
# ==========================================

for feature in [
    "has_requirements",
    "has_acceptance_criteria"
]:

    # Exclude missing feature values
    feature_df = analysis_df.dropna(
        subset=[feature]
    )

    contingency = pd.crosstab(
        feature_df["spec_tool"],
        feature_df[feature].astype(bool)
    )

    chi2, p, dof, expected = chi2_contingency(
        contingency
    )

    # Cramer's V effect size
    total = contingency.to_numpy().sum()

    cramer_v = np.sqrt(
        chi2 / (
            total * min(
                contingency.shape[0] - 1,
                contingency.shape[1] - 1
            )
        )
    )

    print(f"\n=== {feature.upper()} ===")
    print("Chi-square statistic:", chi2)
    print("p-value:", p)
    print("Cramer's V:", cramer_v)
    print("Minimum expected count:", expected.min())

    test_results.append({
        "test": "Chi-square",
        "feature": feature,
        "statistic": chi2,
        "p_value": p,
        "effect_size": cramer_v,
        "effect_size_type": "Cramer's V"
    })


# ==========================================
# 7. Repository-level sensitivity analysis
# ==========================================

repo_stats = analysis_df.groupby(
    ["spec_tool", "repo_id"]
).agg(
    median_words=("n_words", "median"),
    specifications=("n_words", "count")
).reset_index()

repo_summary = repo_stats.groupby(
    "spec_tool"
).agg(
    repositories=("repo_id", "nunique"),
    median_repo_length=("median_words", "median")
)

repo_summary.to_csv(
    results_dir / "rq1_repository_comparison.csv"
)

print("\n=== REPOSITORY-LEVEL COMPARISON ===")
print(repo_summary.round(2).to_string())


# Save statistical test results

test_df = pd.DataFrame(test_results)

test_df["adjusted_p_value"] = multipletests(
    test_df["p_value"],
    method="holm"
)[1]

test_df.to_csv(
    results_dir / "rq1_statistical_tests.csv",
    index=False
)


# ==========================================
# 8. Graph: Specification length boxplot
# ==========================================

plot_tools = tool_stats.loc[
    selected_tools
].sort_values("median_words").index.tolist()

plot_data = [
    analysis_df.loc[
        analysis_df["spec_tool"] == tool,
        "n_words"
    ].to_numpy()
    for tool in plot_tools
]

plt.figure(figsize=(11, 6))

plt.boxplot(
    plot_data,
    vert=False,
    showfliers=False
)

plt.yticks(
    range(1, len(plot_tools) + 1),
    plot_tools
)

plt.xscale("log")
plt.xlabel("Specification Length (Words, Log Scale)")
plt.ylabel("SDD Tool")
plt.title("Specification Length Distribution by SDD Tool")
plt.tight_layout()

plt.savefig(
    results_dir / "rq1_length_boxplot.png",
    dpi=200
)

plt.close()


# ==========================================
# 9. Graph: Requirements comparison
# ==========================================

plot_stats = tool_stats.loc[
    selected_tools
].sort_values("requirements_rate")

plt.figure(figsize=(10, 6))

plt.barh(
    plot_stats.index,
    plot_stats["requirements_rate"] * 100
)

plt.xlabel("Specifications with Detected Requirements (%)")
plt.title("Requirements Across SDD Tools")
plt.xlim(0, 100)
plt.tight_layout()

plt.savefig(
    results_dir / "rq1_requirements_comparison.png",
    dpi=200
)

plt.close()


# ==========================================
# 10. Graph: Acceptance criteria comparison
# ==========================================

plot_stats = tool_stats.loc[
    selected_tools
].sort_values("acceptance_rate")

plt.figure(figsize=(10, 6))

plt.barh(
    plot_stats.index,
    plot_stats["acceptance_rate"] * 100
)

plt.xlabel(
    "Specifications with Detected Acceptance Criteria (%)"
)

plt.title("Acceptance Criteria Across SDD Tools")
plt.xlim(0, 100)
plt.tight_layout()

plt.savefig(
    results_dir / "rq1_acceptance_comparison.png",
    dpi=200
)

plt.close()

print("\nFinal RQ1 analysis complete!")
print("Results saved to results/")