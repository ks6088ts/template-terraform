mock_provider "azurerm" {
  mock_data "azurerm_client_config" {
    defaults = {
      client_id       = "00000000-0000-0000-0000-000000000001"
      object_id       = "00000000-0000-0000-0000-000000000002"
      subscription_id = "00000000-0000-0000-0000-000000000003"
      tenant_id       = "00000000-0000-0000-0000-000000000004"
    }
  }
}

mock_provider "random" {
  override_during = plan

  mock_resource "random_string" {
    defaults = {
      result = "test1234"
    }
  }
}

run "plans_storage_backend_with_defaults" {
  command = plan

  assert {
    condition = alltrue([
      output.resource_group_name == "rg-azureterraformbackend-test1234",
      output.storage_account_name == "satfstatestest1234",
      output.storage_container_name == "tfstates",
    ])
    error_message = "The default plan must create the state container with the generated name."
  }
}
