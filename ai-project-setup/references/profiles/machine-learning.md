# Machine learning

Define the first training, evaluation, or inference milestone. Record the input schema, approved dataset or fixture, baseline metric, and expected output artifact. Identify any reproducibility or compute requirements that affect the first run.

Inspect the environment manifest and local runtime. Research framework support for the selected accelerator, dataset access, and experiment tracking or model serving integrations when required. Check where each tool processes and stores project data.

1. Load an approved small fixture and validate its schema and split boundaries.
2. Run a small training or inference job on the intended runtime.
3. Record the metric or output, then verify the saved artifact can be loaded in a fresh process.

Assign dataset preparation, model code, and evaluation separately. Give dataset schemas, split definitions, and the shared environment manifest one owner.
