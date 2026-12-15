import json
import unittest

from plan_audit import audit


def plan(*changes):
    return {"resource_changes": list(changes)}


def change(address, resource_type, *actions):
    return {"address": address, "type": resource_type, "change": {"actions": list(actions)}}


POLICY = {"protected": ["oci_core_vcn.main", "oci_core_subnet.*"], "allow_destroy": False}


class TestClassify(unittest.TestCase):
    def test_noop(self):
        self.assertEqual(audit.classify({"actions": ["no-op"]}), "no-op")

    def test_read(self):
        self.assertEqual(audit.classify({"actions": ["read"]}), "read")

    def test_create(self):
        self.assertEqual(audit.classify({"actions": ["create"]}), "create")

    def test_update(self):
        self.assertEqual(audit.classify({"actions": ["update"]}), "update")

    def test_delete(self):
        self.assertEqual(audit.classify({"actions": ["delete"]}), "delete")

    def test_replace_delete_create(self):
        self.assertEqual(audit.classify({"actions": ["delete", "create"]}), "replace")

    def test_replace_create_delete(self):
        self.assertEqual(audit.classify({"actions": ["create", "delete"]}), "replace")

    def test_unknown_combination(self):
        self.assertEqual(audit.classify({"actions": ["create", "update"]}), "unknown")

    def test_missing_actions(self):
        self.assertEqual(audit.classify({}), "unknown")

    def test_not_a_dict(self):
        self.assertEqual(audit.classify(None), "unknown")


class TestProtected(unittest.TestCase):
    def test_exact_match(self):
        self.assertTrue(audit.is_protected("oci_core_vcn.main", ["oci_core_vcn.main"]))

    def test_prefix_match(self):
        self.assertTrue(audit.is_protected("oci_core_subnet.app", ["oci_core_subnet.*"]))

    def test_no_match(self):
        self.assertFalse(audit.is_protected("oci_core_subnet.app", ["oci_core_vcn.main"]))

    def test_prefix_needs_the_dot(self):
        self.assertFalse(audit.is_protected("oci_core_subnet_x.app", ["oci_core_subnet.*"]))

    def test_empty_patterns(self):
        self.assertFalse(audit.is_protected("oci_core_vcn.main", []))


class TestAuditPlan(unittest.TestCase):
    def test_non_dict(self):
        self.assertEqual(audit.audit_plan([], POLICY), ["plan document must be a JSON object"])

    def test_missing_resource_changes(self):
        self.assertEqual(audit.audit_plan({}, POLICY), ["plan document has no resource_changes list"])

    def test_quiet_plan_passes(self):
        findings = audit.audit_plan(plan(change("oci_core_subnet.app", "oci_core_subnet", "create")), POLICY)
        self.assertEqual(findings, [])

    def test_protected_delete_is_critical(self):
        findings = audit.audit_plan(plan(change("oci_core_vcn.main", "oci_core_vcn", "delete")), POLICY)
        self.assertTrue(findings[0].startswith("critical: oci_core_vcn.main"))

    def test_protected_replace_is_critical(self):
        findings = audit.audit_plan(plan(change("oci_core_subnet.app", "oci_core_subnet", "delete", "create")), POLICY)
        self.assertTrue(findings[0].startswith("critical: oci_core_subnet.app"))

    def test_protected_update_is_critical(self):
        findings = audit.audit_plan(plan(change("oci_core_vcn.main", "oci_core_vcn", "update")), POLICY)
        self.assertTrue(findings[0].startswith("critical:"))

    def test_stateful_replacement_is_high(self):
        findings = audit.audit_plan(plan(change("oci_core_volume.data", "oci_core_volume", "delete", "create")), POLICY)
        self.assertTrue(findings[0].startswith("high:"))

    def test_destroy_not_allowed(self):
        findings = audit.audit_plan(plan(change("oci_core_vcn.other", "oci_core_vcn", "delete")), POLICY)
        self.assertTrue(findings[0].startswith("high:"))

    def test_destroy_allowed(self):
        findings = audit.audit_plan(plan(change("oci_core_vcn.other", "oci_core_vcn", "delete")), {"allow_destroy": True})
        self.assertEqual(findings, [])

    def test_plain_replacement_is_medium(self):
        findings = audit.audit_plan(plan(change("oci_core_route_table.other", "oci_core_route_table", "delete", "create")), POLICY)
        self.assertTrue(findings[0].startswith("medium:"))

    def test_update_is_low(self):
        findings = audit.audit_plan(plan(change("oci_core_route_table.other", "oci_core_route_table", "update")), POLICY)
        self.assertTrue(findings[0].startswith("low:"))

    def test_unknown_action_is_critical(self):
        findings = audit.audit_plan(plan(change("oci_core_route_table.other", "oci_core_route_table", "create", "update")), POLICY)
        self.assertTrue(findings[0].startswith("critical:"))

    def test_entry_not_object(self):
        findings = audit.audit_plan({"resource_changes": ["nope"]}, POLICY)
        self.assertIn("every resource_changes entry must be a JSON object", findings)


class TestHandle(unittest.TestCase):
    def test_invalid_plan(self):
        self.assertEqual(audit.handle("{", "{}")["error"], "invalid plan JSON")

    def test_invalid_policy(self):
        self.assertEqual(audit.handle("{}", "{")["error"], "invalid policy JSON")

    def test_policy_not_object(self):
        self.assertEqual(audit.handle("{}", "[]")["error"], "policy must be a JSON object")

    def test_empty_policy_allows_only_creates(self):
        result = audit.handle(json.dumps(plan(change("oci_core_subnet.app", "oci_core_subnet", "create"))), "")
        self.assertEqual(result["verdict"], "pass")

    def test_sample_files_fail(self):
        with open("samples/plan.json", encoding="utf-8") as handle_plan:
            plan_raw = handle_plan.read()
        with open("samples/policy.json", encoding="utf-8") as handle_policy:
            policy_raw = handle_policy.read()
        result = audit.handle(plan_raw, policy_raw)
        self.assertEqual(result["verdict"], "fail")
        self.assertEqual(result["counts"]["high"], 2)

    def test_counts(self):
        counts = audit.summarize(["critical: a", "high: b", "high: c", "low: d"])
        self.assertEqual(counts, {"critical": 1, "high": 2, "medium": 0, "low": 1})


if __name__ == "__main__":
    unittest.main()
