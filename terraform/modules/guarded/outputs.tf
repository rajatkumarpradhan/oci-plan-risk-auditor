output "vcn_id" {
  value = oci_core_vcn.main.id
}

output "bucket_name" {
  value = oci_objectstorage_bucket.data.name
}

output "audit_policy" {
  description = "Policy document for plan_audit.audit; the same addresses the module protects."
  value = jsonencode({
    protected = [
      "oci_core_vcn.main",
      "oci_core_subnet.app",
      "oci_objectstorage_bucket.data",
    ]
    allow_destroy = var.allow_destroy
  })
}

output "protected_addresses" {
  value = [
    "oci_core_vcn.main",
    "oci_core_subnet.app",
    "oci_objectstorage_bucket.data",
  ]
}
