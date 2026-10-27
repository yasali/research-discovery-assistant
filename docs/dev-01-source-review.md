# Recorded dev-01 decision

On 27 October 2026, the user replied “approve and move on” to this specific review. Grade 2 for
PICV and the completion criteria below are recorded in `evals/dev.jsonl` with a partial, unfrozen
pool. The [decision evidence](evidence/discover/dev-01-review-decision.md) binds the original card
hash and source paragraphs. Other candidates, claim support and learner evidence remain pending.

The original proposal presented for that decision follows; its pre-approval bytes are preserved in
Git revision `e34430b9283fe1181bde720470d4f52ba4c5c2b9` and hashed in the decision receipt.

---

# dev-01 — bounded source-review card

**Status: agent-prepared proposal; no human judgement recorded.** This card is preparation for
T013/T028, not scientific acceptance, a whole-paper audit or learner evidence.

**Question**: How does the PICV study define and compare training/test partitioning?

**Source**: Elizabeth R. Piette and Jason H. Moore (2018), *Improving machine learning reproducibility
in genetic association studies with proportional instance cross validation (PICV)*.
[Original article / DOI](https://doi.org/10.1186/s13040-018-0167-7),
[CC BY 4.0 licence](https://creativecommons.org/licenses/by/4.0/).
These are BioC-extracted article paragraphs. Images and supplements are not supplied. No source
bytes were changed or acquired in preparing this card.

**Proposed relevance**: 2 (directly relevant), pending the user's source-grounded decision. Valid
alternatives are 1 (partly relevant), 0 (irrelevant), or unjudged. Other candidate papers and the
adequacy of the whole judgement pool are not decided by this card.

**Proposed completion criteria**: The answer should distinguish traditional random allocation of
two-thirds of observations to training and one-third to testing from PICV allocation of that same
ratio within each SNP–SNP genotype. It should explain preservation of relative genotype proportions
and describe the stated train/test comparison: absolute differences in sensitivity, specificity,
positive predictive value and negative predictive value over 1,000 trials for each of 15 scenarios.
Each part must cite the corresponding supplied paragraph and retain the study-specific scope.
No general effectiveness, independent-replication or unread-supplement claim is required.

## Exact frozen evidence

### P1 — METHODS, paragraph PMC5907739:10687

> For each of the 15 scenarios for each investigated prevalence and sample size combination, we perform 1000 replicates of a standard cross validation procedure in which two-thirds of observations are randomly allocated to be used for training and the remaining third is used for testing. The training data is then used to fit the following logistic regression models with and without the SNP-SNP interaction:

Passage ID: `passage:95aae674833a928e2b52c7cff48739f02d4b70538111f78a63232b858a74e9d3`.

Text SHA-256: `747067f9ebed8cabc926b2317ef81e548b281b4f6eac84e82fd881aef09b517d`.

### P2 — METHODS, paragraph PMC5907739:12568

> For the proportional instance cross validation procedure, rather than randomly allocating each observation to be included in the training or testing set, observations are allocated in a genotype-specific fashion (Fig. 1). Two-thirds of the observations of each SNP-SNP genotype are randomly allocated to be used for training and the remaining third is used for testing. Therefore the same total proportion of individuals used for training versus testing is maintained as in the traditional cross validation procedure, and additionally, the relative proportions of each genotype are preserved between the overall data set and the training and testing partitions. Model fitting with the training data, testing data predictions, and performance measure calculations are conducted as for the traditional cross validation.

Passage ID: `passage:27bd8254e882ccd87449dd556847b73472e32f4728533f4476615d559a3e283f`.

Text SHA-256: `e94e6830df05fe5d37e29a30ca717888d56f1f2807d166ee4570297f0d9c3dab`.

### P3 — METHODS, paragraph PMC5907739:13480

> For both traditional cross validation and PICV, we calculate the absolute value of the difference between training and testing for each of four performance measures (sensitivity, specificity, positive predictive value, and negative predictive value) over 1000 trials for each of the 15 scenarios. We calculate p-values for the two-sample Kolmogorov-Smirnov test with the null hypothesis that there is no difference between the traditional cross validation implementation and PICV distributions of the difference between training and testing for each performance measure, with the one-sided alternative that the PICV distribution is smaller, with a significance threshold of α = 0.05.

Passage ID: `passage:54ed49532fc98f197457b7be5c6f2605db59ebe120e841117e8e26c176b34c9b`.

Text SHA-256: `bc5e8ba24249b244e9039c413adf55f8ec5a7d91156b588b0e848b6b1ce26510`.

## Identity and requested judgement

Corpus: `corpus:3b7b03c6d4bb188ae4eb13913dd0336a961f6adf9cb7f932f4d4b875706a98ac`.
Paper: `openalex:W2807111212`; version: `snapshot:b3aab91719328be103af0cb1`.
Original BioC bytes SHA-256:
`f0567d6a6906a4618d4949a301e8c974a997a61141f550a2c17345b48bdee8d7`.

After inspecting these paragraphs, the user can accept grade 2 and the proposed criteria, change
the grade/criteria with a source basis, or leave the item unjudged. A specific acceptance applies
only to this PICV candidate and these criteria for dev-01. It does not approve the remaining
candidate pool, fifteen-task set, pilot rights review, generated research claims or release gate.
If the user accepts, record the actual reply/date with reviewer identity “user in this chat”;
do not invent a legal name or claim that the full paper was inspected. The reviewed pool remains
partial until its other decisions and adequacy are actually reviewed.
