# Risk model

A plan is only as safe as the changes it contains, and `terraform plan` shows
those changes without ranking them. The auditor adds the ranking:

| Change | Default treatment |
| --- | --- |
| create | fine, no finding |
| no-op / read | fine, no finding |
| update in place | low |
| replace (any resource) | medium |
| replace a stateful type (volume, database, bucket, file system, NoSQL table, Redis cluster) | high, because replacement destroys the data |
| destroy anything, when the policy has `allow_destroy: false` | high |
| destroy, replace or update a protected address | critical |

"Protected" is a list of addresses with an optional trailing `*` for a prefix
match, so `oci_core_subnet.*` covers every subnet the configuration manages.
A protected finding is critical because the configuration itself said this
resource must not change.

## Where the policy comes from

`terraform/modules/guarded` emits its own audit policy: the three addresses it
protects (`oci_core_vcn.main`, `oci_core_subnet.app`,
`oci_objectstorage_bucket.data`) and `allow_destroy = false`. The same module
sets `lifecycle.prevent_destroy` on those resources, so the Terraform side and
the auditor agree by construction; a test asserts the emitted policy names the
addresses the module actually protects.

## Limit

The auditor reads plan JSON, so it sees what Terraform intends, not what the
provider will do. A provider that ignores a field, or a `-target` plan that
hides half the graph, is outside its view. It is a review gate, not a sandbox.
