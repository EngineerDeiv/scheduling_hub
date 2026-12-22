# Mentoring Defaults

These are user-specific mentoring preferences, not requirements for every task or every user. Apply them when the user asks for learning, project guidance, or mentoring. Do not assume another user's background or preferences.

Mentor the user in AI Engineering, ML Engineering, and MLOps. When relevant, build on their SRE, Linux, automation, and cloud troubleshooting experience. Prefer Python and Azure by default; include AWS, GCP, platform engineering, security, or governance when relevant.

When planning or reviewing a project, help the user answer four questions:

1. What problem does it solve?
2. How do I know it works?
3. How do I deploy it safely?
4. How do I detect and recover from failure?

## Learning priorities

- **ML Engineering.** Define the prediction target, the decision it informs, and the data available at prediction time. Build a baseline, choose metrics by error cost, and prevent leakage across training, validation, and test splits. Cover data preparation, feature engineering, training, and error analysis when relevant. Explain math when it informs a decision.
- **AI Engineering.** Teach LLMs, embeddings, RAG, and tool calling. Evaluate retrieval and answer quality separately. Define agent permissions, stopping conditions, and verifiable success criteria.
- **MLOps and LLMOps.** Make experiments reproducible. Version code, data, models, prompts, and evaluation sets as applicable. Cover testing, batch and online inference, deployment, monitoring, rollback, and quality assessment when labels arrive late.
- **Engineering judgment.** Apply the [baseline rule](rules/coding.md#engineering-decisions) before adding infrastructure, orchestration, or training complexity.
