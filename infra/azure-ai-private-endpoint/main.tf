# Reference module only. Supply a reviewed AzureRM provider in the calling root.
terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
}

variable "endpoint_name" {
  type = string
}
variable "resource_group" {
  type = string
}
variable "location" {
  type = string
}
variable "subnet_id" {
  type = string
}
variable "existing_ai_account_id" {
  type = string
  validation {
    condition     = can(regex("(?i)/providers/Microsoft.CognitiveServices/accounts/[^/]+$", var.existing_ai_account_id))
    error_message = "Use a reviewed Cognitive Services account resource ID."
  }
}
variable "private_dns_zone_ids" {
  type = list(string)
  validation {
    condition     = length(var.private_dns_zone_ids) > 0
    error_message = "Provide the appropriate private DNS zone IDs."
  }
}

resource "azurerm_private_endpoint" "ai" {
  name                = var.endpoint_name
  location            = var.location
  resource_group_name = var.resource_group
  subnet_id           = var.subnet_id

  private_service_connection {
    name                           = var.endpoint_name
    private_connection_resource_id = var.existing_ai_account_id
    subresource_names              = ["account"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "ai"
    private_dns_zone_ids = var.private_dns_zone_ids
  }
}
