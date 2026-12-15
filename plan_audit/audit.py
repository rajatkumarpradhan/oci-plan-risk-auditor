"""Classify the risk of a Terraform plan before anyone applies it.

Reads the JSON that `terraform show -json plan.out` produces, plus a small
policy file, and reports the changes that a reviewer should stop on:

  - deleting or replacing a resource listed as protected,
  - replacing a stateful resource type (databases, volumes, buckets, file
    systems), where replacement means data loss,
  - destroying anything at all when the policy does not allow destroys.

Offline: it reads JSON files and never calls Terraform or OCI.

Plan JSON is consumed through the documented resource_changes shape:

  {"resource_changes": [{"address": "oci_core_vcn.main",
                         "type": "oci_core_vcn",
                         "change": {"actions": ["delete"]}}]}

NOTE: the bundled sample plan is simulated, hand-written JSON, not real
Terraform output from a tenancy.
"""

import json
import sys

STATEFUL_TYPES = (
    "oci_core_volume",
    "oci_database_db_system",
    "oci_database_autonomous_database",
    "oci_objectstorage_bucket",
    "oci_file_storage_file_system",
    "oci_mysql_mysql_db_system",
    "oci_nosql_table",
    "oci_redis_redis_cluster",
)

REPLACEMENT_ACTIONS = (("delete", "create"), ("create", "delete"))


def actions_of(change):
    """Return the action list from a change block, normalised to a tuple."""
    if not isinstance(change, dict):
        return ()
    actions = change.get("actions")
    if not isinstance(actions, list):
        return ()
    return tuple(str(action) for action in actions)


def classify(change):
    """Classify one change block: no-op, read, create, update, replace, delete or unknown."""
    actions = actions_of(change)
    if not actions:
        return "unknown"
    if actions in REPLACEMENT_ACTIONS:
        return "replace"
    if actions == ("no-op",):
        return "no-op"
    if actions == ("read",):
        return "read"
    if actions == ("create",):
        return "create"
    if actions == ("update",):
        return "update"
    if actions == ("delete",):
        return "delete"
    return "unknown"


def is_protected(address, patterns):
    """True when the address matches a protected pattern exactly or by prefix wildcard."""
    if not isinstance(patterns, list):
        return False
    for pattern in patterns:
        if not isinstance(pattern, str):
            continue
        if pattern.endswith("*"):
            if address.startswith(pattern[:-1]):
                return True
        elif address == pattern:
            return True
    return False


def audit_plan(plan, policy):
    """Audit a parsed plan document against a policy. Returns findings."""
    if not isinstance(plan, dict):
        return ["plan document must be a JSON object"]
    changes = plan.get("resource_changes")
    if not isinstance(changes, list):
        return ["plan document has no resource_changes list"]
    protected = policy.get("protected", []) if isinstance(policy, dict) else []
    allow_destroy = bool(policy.get("allow_destroy", False)) if isinstance(policy, dict) else False

    findings = []
    for entry in changes:
        if not isinstance(entry, dict):
            findings.append("every resource_changes entry must be a JSON object")
            continue
        address = entry.get("address") or "<unnamed>"
        resource_type = entry.get("type") or ""
        kind = classify(entry.get("change"))
        if kind in ("no-op", "read", "create"):
            continue
        if kind == "unknown":
            findings.append("critical: %s has an unrecognised action list" % address)
            continue
        if is_protected(address, protected):
            findings.append("critical: %s is protected and would be %s" % (address, "replaced" if kind == "replace" else "deleted" if kind == "delete" else "updated"))
            continue
        if kind == "replace" and resource_type in STATEFUL_TYPES:
            findings.append("high: %s (%s) would be replaced, which destroys its data" % (address, resource_type))
            continue
        if kind == "delete":
            if not allow_destroy:
                findings.append("high: %s would be destroyed and the policy does not allow destroys" % address)
            continue
        if kind == "replace":
            findings.append("medium: %s would be replaced" % address)
        elif kind == "update":
            findings.append("low: %s would be updated in place" % address)
    return findings


def summarize(findings):
    """Return counts by severity for a finding list."""
    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for finding in findings:
        severity = finding.split(":", 1)[0]
        if severity in counts:
            counts[severity] += 1
    return counts


def handle(plan_raw, policy_raw):
    """Entry point: raw JSON strings -> result dict."""
    try:
        plan = json.loads(plan_raw)
    except (TypeError, ValueError):
        return {"ok": False, "error": "invalid plan JSON"}
    try:
        policy = json.loads(policy_raw) if policy_raw else {}
    except (TypeError, ValueError):
        return {"ok": False, "error": "invalid policy JSON"}
    if not isinstance(policy, dict):
        return {"ok": False, "error": "policy must be a JSON object"}
    findings = audit_plan(plan, policy)
    counts = summarize(findings)
    return {
        "ok": True,
        "verdict": "fail" if counts["critical"] or counts["high"] else "pass",
        "counts": counts,
        "findings": findings,
    }


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print("usage: python -m plan_audit.audit <plan.json> [policy.json]", file=sys.stderr)
        return 2
    with open(argv[0], "r", encoding="utf-8") as handle_in:
        plan_raw = handle_in.read()
    policy_raw = ""
    if len(argv) > 1:
        with open(argv[1], "r", encoding="utf-8") as handle_in:
            policy_raw = handle_in.read()
    result = handle(plan_raw, policy_raw)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result.get("verdict") == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
