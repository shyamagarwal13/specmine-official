import pandas as pd

manual = pd.read_csv("results/manual_validation.csv")
automated = pd.read_csv("results/validation_automated_labels.csv")

df = manual.merge(automated, on="sample_id", validate="one_to_one")

# Identify false negatives
req_fn = df[
    (df["manual_requirements"] == 1) &
    (df["has_requirements"] == 0)
]

ac_fn = df[
    (df["manual_acceptance_criteria"] == 1) &
    (df["has_acceptance_criteria"] == 0)
]

columns = ["sample_id", "spec_tool", "file_path"]

print("\nREQUIREMENTS FALSE NEGATIVES")
print(req_fn[columns].to_string(index=False))

print("\nACCEPTANCE CRITERIA FALSE NEGATIVES")
print(ac_fn[columns].to_string(index=False))

print("\nRequirements false negatives by tool:")
print(req_fn["spec_tool"].value_counts())

print("\nAcceptance criteria false negatives by tool:")
print(ac_fn["spec_tool"].value_counts())

# Save complete specifications for investigation
req_fn.to_csv("results/requirements_false_negatives.csv", index=False)
ac_fn.to_csv("results/acceptance_false_negatives.csv", index=False)