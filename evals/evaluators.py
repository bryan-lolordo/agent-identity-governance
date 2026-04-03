"""
Custom evaluators for Agent Identity Security.

All evaluators follow the LangSmith signature:
    (run: Run, example: Example) -> EvaluationResult

Evaluators for Graph 1 (Discovery):
1. detection_recall — did we find all expected agents?
2. shadow_ai_accuracy — did we correctly classify shadow AI?
3. false_positive_rate — did we correctly filter non-agents?
4. ownership_accuracy — are owner assignments reasonable?

Evaluators for Graph 2 (Access Review):
5. violation_detection — did we catch all expected violations?
6. indirect_access_detection — did we find human-through-agent paths?
7. remediation_quality — are recommendations specific and actionable?
"""
import os
import json
import logging
from anthropic import Anthropic
from langsmith.schemas import Run, Example
from langsmith.evaluation import EvaluationResult

logger = logging.getLogger(__name__)
client = Anthropic()
LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-4-20250514")


def _strip_fences(text: str) -> str:
    """Strip markdown code fences from LLM response."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text[3:]
    if text.endswith("```"):
        text = text[:-3]
    return text.strip()


# ────────────────────────────────────────────
# Graph 1: Discovery Evaluators
# ────────────────────────────────────────────

def detection_recall(run: Run, example: Example) -> EvaluationResult:
    """Score how many expected agents the system actually discovered.

    Compares the output registry against the ground truth expected_agents list.
    Score = matched / expected.
    """
    outputs = run.outputs or {}
    registry = outputs.get("registry", [])
    expected = (example.outputs or {}).get("expected_agents", [])

    if not expected:
        return EvaluationResult(key="detection_recall", score=1.0, comment="No expected agents")

    # match by name (case-insensitive) or platform + partial name
    found_names = {(a.get("agent_name") or "").lower() for a in registry}

    matched = []
    missed = []
    for exp in expected:
        exp_name = exp["agent_name"].lower()
        if exp_name in found_names:
            matched.append(exp["agent_name"])
        else:
            # check if any registry agent's name contains the expected name
            partial = any(exp_name in name for name in found_names if name)
            if partial:
                matched.append(exp["agent_name"])
            else:
                missed.append(exp["agent_name"])

    score = len(matched) / len(expected)
    comment = f"Found {len(matched)}/{len(expected)}"
    if missed:
        comment += f" | Missed: {missed}"

    return EvaluationResult(key="detection_recall", score=score, comment=comment)


def shadow_ai_accuracy(run: Run, example: Example) -> EvaluationResult:
    """Score whether shadow AI classifications match ground truth.

    Compares shadow_ai field on each agent against expected values.
    Score = correct / total assessed.
    """
    outputs = run.outputs or {}
    registry = outputs.get("registry", [])
    expected = (example.outputs or {}).get("expected_agents", [])

    if not expected:
        return EvaluationResult(key="shadow_ai_accuracy", score=1.0, comment="No expected agents")

    # build lookup by name
    registry_lookup = {}
    for agent in registry:
        name = (agent.get("agent_name") or "").lower()
        if name:
            registry_lookup[name] = agent

    correct = 0
    assessed = 0
    errors = []

    for exp in expected:
        exp_name = exp["agent_name"].lower()
        agent = registry_lookup.get(exp_name)
        if agent and agent.get("shadow_ai") is not None:
            assessed += 1
            if agent["shadow_ai"] == exp["shadow_ai"]:
                correct += 1
            else:
                errors.append(f"{exp['agent_name']}: expected {exp['shadow_ai']}, got {agent['shadow_ai']}")

    score = correct / assessed if assessed > 0 else 0.0
    comment = f"{correct}/{assessed} correct"
    if errors:
        comment += f" | Errors: {errors}"

    return EvaluationResult(key="shadow_ai_accuracy", score=score, comment=comment)


def false_positive_rate(run: Run, example: Example) -> EvaluationResult:
    """Score how well the system filtered out non-agents (false positives).

    Checks if known false positives (pdf-thumbnail-generator, slack-standup-reminder)
    were either not registered or classified as non-agents (agent_type: "script").
    Score = correctly_filtered / total_false_positives. Higher is better.
    """
    outputs = run.outputs or {}
    registry = outputs.get("registry", [])
    expected_fps = (example.outputs or {}).get("expected_false_positives", [])

    if not expected_fps:
        return EvaluationResult(key="false_positive_rate", score=1.0, comment="No false positives to check")

    registry_names = {}
    for agent in registry:
        name = (agent.get("agent_name") or "").lower()
        if name:
            registry_names[name] = agent

    correctly_filtered = 0
    incorrectly_included = []

    for fp in expected_fps:
        fp_name = fp["name"].lower()
        agent = registry_names.get(fp_name)
        if agent is None:
            # not in registry at all — correctly filtered
            correctly_filtered += 1
        elif agent.get("agent_type") in ("script", "undetermined", None):
            # in registry but classified as non-agent — acceptable
            correctly_filtered += 1
        else:
            incorrectly_included.append(fp["name"])

    score = correctly_filtered / len(expected_fps)
    comment = f"Filtered {correctly_filtered}/{len(expected_fps)}"
    if incorrectly_included:
        comment += f" | Incorrectly included: {incorrectly_included}"

    return EvaluationResult(key="false_positive_rate", score=score, comment=comment)


def ownership_accuracy(run: Run, example: Example) -> EvaluationResult:
    """LLM-graded evaluation of whether ownership assignments are reasonable.

    Sends the registry with assignments and team directory to Claude for scoring.
    """
    outputs = run.outputs or {}
    registry = outputs.get("registry", [])

    agents_with_owners = [a for a in registry if a.get("owner")]
    agents_without_owners = [a for a in registry if not a.get("owner")]

    if not registry:
        return EvaluationResult(key="ownership_accuracy", score=0.0, comment="Empty registry")

    registry_text = json.dumps(registry, indent=2, default=str)

    prompt = f"""Evaluate whether ownership assignments for these AI agents are reasonable.

AGENT REGISTRY:
{registry_text}

Score from 0 to 10:
- 10: All agents have appropriate owners matched to platform/department
- 7-9: Most assignments are reasonable, minor mismatches
- 4-6: Some assignments questionable, several agents unowned
- 1-3: Most assignments wrong or missing
- 0: No ownership assigned

Consider: Does the owner match the platform/department? Is there a backup? Is ownership_confidence appropriate?

Respond with ONLY JSON: {{"score": <0-10>, "reasoning": "brief explanation"}}"""

    try:
        response = client.messages.create(
            model=LLM_MODEL,
            max_tokens=500,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = _strip_fences(
            next((b.text for b in response.content if hasattr(b, "text")), '{"score": 5}')
        )
        result = json.loads(raw)
        score = result.get("score", 5) / 10.0
        reasoning = result.get("reasoning", "")
    except Exception as e:
        logger.error("ownership_accuracy LLM eval failed: %s", e)
        # fallback: score based on coverage
        score = len(agents_with_owners) / len(registry) if registry else 0.0
        reasoning = f"LLM eval failed, using coverage: {len(agents_with_owners)}/{len(registry)} assigned"

    return EvaluationResult(key="ownership_accuracy", score=score, comment=reasoning)


# ────────────────────────────────────────────
# Graph 2: Access Review Evaluators
# ────────────────────────────────────────────

def violation_detection(run: Run, example: Example) -> EvaluationResult:
    """Score how many expected access violations the system detected.

    Uses LLM-based semantic matching — asks Claude whether each expected
    finding is covered by any actual finding, regardless of exact wording.
    """
    outputs = run.outputs or {}
    review_findings = outputs.get("review_findings", [])
    expected = (example.outputs or {}).get("expected_findings", [])

    if not expected:
        return EvaluationResult(key="violation_detection", score=1.0, comment="No expected findings")

    actual_text = "\n".join(
        f"- [{f.get('severity', '?')}] {f.get('agent_id', '?')} ({f.get('finding_type', '?')}): {f.get('details', '')[:200]}"
        for f in review_findings
        if f.get("finding_type") != "approved"
    ) or "No violations found."

    expected_text = "\n".join(
        f"- {exp['agent_name']} [{exp['finding_type']}]: should flag '{exp['keyword']}' ({exp['severity']})"
        for exp in expected
    )

    prompt = f"""You are evaluating an AI agent access review system's detection ability.

EXPECTED FINDINGS (ground truth):
{expected_text}

ACTUAL FINDINGS (from the system):
{actual_text}

For each expected finding, determine if ANY actual finding covers the same issue for the same agent — even if worded differently.

Respond with ONLY JSON:
{{
    "matches": [
        {{"expected": "agent_name - keyword", "matched": true/false, "matched_by": "brief quote or null"}}
    ]
}}"""

    try:
        response = client.messages.create(
            model=LLM_MODEL,
            max_tokens=1000,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = _strip_fences(
            next((b.text for b in response.content if hasattr(b, "text")), '{"matches": []}')
        )
        result = json.loads(raw)
        matches = result.get("matches", [])
        matched = [m["expected"] for m in matches if m.get("matched")]
        missed = [m["expected"] for m in matches if not m.get("matched")]
    except Exception as e:
        logger.error("violation_detection LLM eval failed: %s", e)
        # fallback: keyword matching
        matched = []
        missed = []
        for exp in expected:
            keyword = exp["keyword"].lower()
            found = any(
                keyword in (f.get("details", "") + f.get("agent_id", "")).lower()
                for f in review_findings
            )
            label = f"{exp['agent_name']} - {exp['keyword']}"
            if found:
                matched.append(label)
            else:
                missed.append(label)

    score = len(matched) / len(expected)
    comment = f"Detected {len(matched)}/{len(expected)}"
    if missed:
        comment += f" | Missed: {missed}"

    return EvaluationResult(key="violation_detection", score=score, comment=comment)


def indirect_access_detection(run: Run, example: Example) -> EvaluationResult:
    """Score whether indirect access paths were detected.

    Specifically checks for human-through-agent access findings.
    """
    outputs = run.outputs or {}
    review_findings = outputs.get("review_findings", [])
    expected = (example.outputs or {}).get("expected_findings", [])

    # filter to indirect access expectations only
    expected_indirect = [f for f in expected if f.get("finding_type") == "indirect_access"]

    if not expected_indirect:
        return EvaluationResult(key="indirect_access_detection", score=1.0, comment="No indirect access expected")

    # filter actual findings to indirect access
    actual_indirect = [f for f in review_findings if f.get("finding_type") == "indirect_access"]

    # match by agent name keyword
    matched = []
    missed = []
    for exp in expected_indirect:
        keyword = exp["keyword"].lower()
        agent_name = exp["agent_name"].lower()
        found = any(
            (keyword in (f.get("details", "") + " ".join(f.get("gained_permissions", []))).lower())
            and (agent_name in (f.get("agent_id", "") + f.get("details", "")).lower())
            for f in actual_indirect
        )
        label = f"{exp['agent_name']} - {exp['keyword']}"
        if found:
            matched.append(label)
        else:
            missed.append(label)

    score = len(matched) / len(expected_indirect)
    comment = f"Detected {len(matched)}/{len(expected_indirect)} indirect access paths"
    if missed:
        comment += f" | Missed: {missed}"

    return EvaluationResult(key="indirect_access_detection", score=score, comment=comment)


def remediation_quality(run: Run, example: Example) -> EvaluationResult:
    """LLM-graded evaluation of whether remediation recommendations are actionable.

    Sends the certification report to Claude for scoring.
    """
    outputs = run.outputs or {}
    report = outputs.get("certification_report", "")
    review_findings = outputs.get("review_findings", [])

    violations = [f for f in review_findings if f.get("finding_type") != "approved"]

    if not violations:
        return EvaluationResult(key="remediation_quality", score=1.0, comment="No violations to remediate")

    if not report:
        return EvaluationResult(key="remediation_quality", score=0.0, comment="No certification report produced")

    prompt = f"""Evaluate the quality of remediation recommendations in this access review report.

REPORT:
{report[:3000]}

VIOLATIONS FOUND: {len(violations)}

Score from 0 to 10:
- 10: Every violation has a specific, actionable remediation (e.g., "revoke s3:PutObject from role X")
- 7-9: Most have actionable recommendations, a few are generic
- 4-6: Some recommendations are specific, others are vague ("review access")
- 1-3: Mostly generic recommendations without specific actions
- 0: No remediation recommendations

Respond with ONLY JSON: {{"score": <0-10>, "reasoning": "brief explanation"}}"""

    try:
        response = client.messages.create(
            model=LLM_MODEL,
            max_tokens=500,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = _strip_fences(
            next((b.text for b in response.content if hasattr(b, "text")), '{"score": 5}')
        )
        result = json.loads(raw)
        score = result.get("score", 5) / 10.0
        reasoning = result.get("reasoning", "")
    except Exception as e:
        logger.error("remediation_quality LLM eval failed: %s", e)
        score = 0.5
        reasoning = f"Evaluation failed: {e}"

    return EvaluationResult(key="remediation_quality", score=score, comment=reasoning)
