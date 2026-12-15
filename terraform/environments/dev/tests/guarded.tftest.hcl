mock_provider "oci" {
  mock_data "oci_objectstorage_namespace" {
    defaults = {
      namespace = "tftestnamespace"
    }
  }
}

variables {
  tenancy_ocid     = "ocid1.tenancy.oc1..tftestplaceholder"
  compartment_ocid = "ocid1.compartment.oc1..tftestplaceholder"
}

run "protected_resources_are_the_ones_the_auditor_checks" {
  command = plan

  assert {
    condition     = length(output.protected_addresses) == 3
    error_message = "Expected three protected addresses: vcn, subnet and bucket."
  }

  assert {
    condition     = contains(output.protected_addresses, "oci_core_vcn.main")
    error_message = "The VCN must be protected."
  }

  assert {
    condition     = contains(output.protected_addresses, "oci_objectstorage_bucket.data")
    error_message = "The bucket must be protected."
  }

  assert {
    condition     = jsondecode(output.audit_policy).allow_destroy == false
    error_message = "The generated policy must not allow destroys."
  }

  assert {
    condition     = contains(jsondecode(output.audit_policy).protected, "oci_core_subnet.app")
    error_message = "The generated policy must protect the subnet."
  }
}
