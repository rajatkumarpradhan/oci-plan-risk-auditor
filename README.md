# oci-plan-risk-auditor

Reads `terraform show -json` plan output and ranks every change by risk before
anyone runs `apply`: protected resources that would be deleted, replaced or
updated; stateful resources (databases, volumes, buckets, file systems) that
would be replaced and lose their data; and destroys that the policy does not
allow. Ships with the Terraform it audits, where the same resources carry
`lifecycle.prevent_destroy` and the module emits the policy the auditor reads.

## What is in here

```
plan_audit/audit.py                      plan classifier and CLI (stdlib only)
samples/plan.json, samples/policy.json   simulated sample plan and policy
tests/test_audit.py                      34 unittest cases
terraform/modules/guarded/               vcn + subnet + bucket with prevent_destroy
terraform/environments/dev/              dev wiring and providers
terraform/environments/dev/tests/        terraform test asserting the emitted policy
docs/risk-model.md                       how each change class is treated
.github/workflows/ci.yml                 CI: terraform + python 3.10/3.11/3.12
```

## Running it

```bash
python3 -m unittest discover -s tests -v
terraform show -json plan.out > plan.json
python3 -m plan_audit.audit plan.json policy.json      # exit 1 on critical/high
```

Policy file:

```json
{"protected": ["oci_core_vcn.main", "oci_core_subnet.*"], "allow_destroy": false}
```

Terraform side:

```bash
cd terraform/environments/dev
terraform init -backend=false
terraform validate
terraform test
```

## How changes are ranked

| Change | Finding |
| --- | --- |
| create, no-op, read | none |
| update in place | low |
| replace | medium |
| replace a stateful type | high |
| destroy with `allow_destroy: false` | high |
| delete, replace or update a protected address | critical |

Full reasoning in `docs/risk-model.md`. `verdict` is `fail` when any critical or
high finding is present, so the command works as a CI gate.

## Design notes

- The auditor is a pure function over two JSON documents, so every rule is
  testable without Terraform.
- Protected addresses use an exact match or a trailing `*` prefix match;
  `oci_core_subnet.*` does not match `oci_core_subnet_x.app`.
- The module emits its audit policy as JSON (`audit_policy` output), and a test
  asserts the emitted addresses are the ones the module protects, so the two
  halves cannot drift apart silently.

## Deployment status

**Not deployed.** Nothing here has been applied to a real tenancy. The
Terraform is validated and asserted with a mocked provider at plan time; the
auditor and its tests run locally and in CI. No OCI resource was created, no
tenancy credentials are included, and nothing in this repository is real plan
output from a live tenancy. `samples/plan.json` and `samples/policy.json` are
hand-written, simulated documents, labelled as such in each file.

## Tests

- Python: 34 unittest cases covering the action classifier, protected address
  matching, every severity branch, malformed input, and the sample documents.
- Terraform: 1 `terraform test` plan run with 5 assertions on the emitted audit
  policy and protected address list.

## License

MIT
