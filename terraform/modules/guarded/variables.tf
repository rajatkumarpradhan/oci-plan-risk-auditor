variable "compartment_ocid" {
  type = string
}

variable "name_prefix" {
  type    = string
  default = "app"
}

variable "allow_destroy" {
  type        = bool
  default     = false
  description = "When false, the resources carry prevent_destroy and the audit policy forbids destroys."
}
