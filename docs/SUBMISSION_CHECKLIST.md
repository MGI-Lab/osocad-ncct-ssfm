# Manuscript release checklist

1. Record the manuscript version, classifier checksum and figure commit. Use the [v2.0.0 weights](https://github.com/MGI-Lab/osocad-ncct-ssfm/releases/tag/v2.0.0) and the [manuscript panels on main](https://github.com/MGI-Lab/osocad-ncct-ssfm/tree/main/paper_plots).
2. Verify the classifier and encoder against [the model index](../models/MODEL_INDEX.tsv). Test the inference and training examples in [the model guide](VIT_BASE.md).
3. Run the [aggregate and display checks](VALIDATION.md). Review the seven clinical cohort summaries, the comparator definitions in Table 3, the common subset in S4, and the 16 statistical panels.
4. Check the final release assets and figure metadata against [the public data boundary](../PRIVACY.md). Keep clinical inputs and individual predictions in the approved institutional environment.
5. Confirm that the release links and both model downloads resolve from a fresh checkout. Reference the exact version in the manuscript and follow the applicable institutional terms for controlled data.
