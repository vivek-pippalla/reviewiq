# ReviewIQ learning roadmap

This handbook expands the original learning and interview guide from Git commit `1680a49`. Start with a journey, follow its code, then explain the failure path from memory. Use the [architecture decisions](../architecture/ARCHITECTURE_DECISIONS.md) for rationale and the [release review](../reports/RELEASE_REVIEW.md) for evidence.

| Session | Read | Produce from memory |
| --- | --- | --- |
| 1 | [Project](01_PROJECT_EXPLAINED.md), [stack](02_TECH_STACK.md) | A system diagram and 60-second explanation |
| 2 | [Code walkthrough](03_CODE_WALKTHROUGH.md), [backend and database](06_BACKEND_AND_DATABASE.md) | A CSV import sequence with one retry |
| 3 | [ML and NLP](04_ML_AND_NLP.md) | A model-role map and one hand-worked sentiment example |
| 4 | [Retrieval and LLMs](05_RAG_AND_LLM.md) | A citation trace and hand-calculated ranking metrics |
| 5 | [Testing and deployment](07_TESTING_AND_DEPLOYMENT.md), [engineering challenges](08_ENGINEERING_CHALLENGES.md) | Explain an outage, a recovery and the limits of the evidence |
| 6 | [Practical exercises](11_PRACTICAL_EXERCISES.md) | Inspect real code and check your predictions |
| 7 | [Interview questions](09_INTERVIEW_QUESTIONS.md), [demo](10_INTERVIEW_DEMO.md) | A five-minute demo and follow-up answers |

Practice in three passes: identify inputs and outputs, trace state and ownership across boundaries, then defend a choice against an alternative. Label each claim **implemented**, **measured on fixtures**, or **proposed**. Compare your explanation with the cited source after answering.
