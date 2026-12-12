import pandas as pd

manual = pd.read_csv("results/manual_validation.csv")
automated = pd.read_csv("results/validation_automated_labels.csv")

df = manual.merge(
    automated,
    on="sample_id",
    validate="one_to_one"
)

assert len(df) == 40

def evaluate(name, actual, predicted):
    actual = actual.astype(int)
    predicted = predicted.astype(int)

    tp = ((actual == 1) & (predicted == 1)).sum()
    tn = ((actual == 0) & (predicted == 0)).sum()
    fp = ((actual == 0) & (predicted == 1)).sum()
    fn = ((actual == 1) & (predicted == 0)).sum()

    accuracy = (tp + tn) / len(actual)
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0
    )

    print(f"\n{name}")
    print(f"TP: {tp}, TN: {tn}, FP: {fp}, FN: {fn}")
    print(f"Accuracy:  {accuracy:.4f}")
    print(f"Precision: {precision:.4f}")
    print(f"Recall:    {recall:.4f}")
    print(f"F1 Score:  {f1:.4f}")

evaluate(
    "Requirements Detection",
    df["manual_requirements"],
    df["has_requirements"]
)

evaluate(
    "Acceptance Criteria Detection",
    df["manual_acceptance_criteria"],
    df["has_acceptance_criteria"]
)