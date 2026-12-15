data "oci_objectstorage_namespace" "this" {
  compartment_id = var.compartment_ocid
}

resource "oci_core_vcn" "main" {
  compartment_id = var.compartment_ocid
  cidr_blocks    = ["10.0.0.0/16"]
  display_name   = "${var.name_prefix}-vcn"

  lifecycle {
    prevent_destroy = true
  }
}

resource "oci_core_subnet" "app" {
  compartment_id = var.compartment_ocid
  vcn_id         = oci_core_vcn.main.id
  cidr_block     = "10.0.1.0/24"
  display_name   = "${var.name_prefix}-subnet"

  lifecycle {
    prevent_destroy = true
  }
}

resource "oci_objectstorage_bucket" "data" {
  compartment_id = var.compartment_ocid
  namespace      = data.oci_objectstorage_namespace.this.namespace
  name           = "${var.name_prefix}-data"
  access_type    = "NoPublicAccess"

  lifecycle {
    prevent_destroy = true
  }
}
