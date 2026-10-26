# Discover development rubric

Status: requirements/scoring design prepared before model tuning. Proposed development relevance
labels are agent-written and pending human source review. They are not verified gold labels.

Use grades 2 (directly relevant), 1 (partly relevant/contextual) and 0 (irrelevant), with an original
source basis, reviewer and date for each judged paper. Unjudged papers stay unjudged; do not turn
them into zeros. Review a pooled candidate list independently of one system's chosen rank order.
Freeze the judged pool and task/subtopic split before scoring model quality. Report judged coverage,
Recall@10 and nDCG@10 only against an adequate declared pool; otherwise mark them unavailable.

Audit all material claims in the declared run sample, including comparison cells and disagreements.
Record supported / unsupported / contradicted / insufficient-evidence, the exact source version
and passage, evidence level, conditions, units and denominator. An inference must identify premises.
A matching citation ID or schema-valid output is not evidence of semantic support. Treat reference
lists and review retellings separately from independently produced experimental results.

Supported-claim precision = supported audited material claims / all audited material claims.
An empty claim set has undefined precision, not 100%. Record numerator, denominator, sample and
unaudited count. A fabricated core conclusion fails the task regardless of other correct claims.
The acceptance target remains at least 90% supported audited material claims, with task completion,
coverage, failures, uncertainty, latency and resource use alongside it. No result has been measured.

Task success requires answering the requested dimensions with justified access/uncertainty limits.
A transparent partial result may pass the missing-evidence behavior check; it does not count as a
completed scientific comparison. Preserve every failure, timeout, cancellation and empty result.
Repeated runs share the same corpus/model/tools/root ceilings and recorded configuration.

Held-out questions and final gold labels are maintained outside normal coding-agent context.
Do not discover their path, read them, copy them into this repository, or adjust their expectations.
Human learning evidence remains separate from source/claim audit and agent-run software checks.
