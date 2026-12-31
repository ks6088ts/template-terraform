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

run "all_services_disabled_by_default" {
  command = plan

  assert {
    condition = alltrue([
      output.resource_group_name == "rg-azuredatasto-test1234",
      length(module.cosmosdb) == 0,
      length(module.storage) == 0,
      length(module.keyvault) == 0,
      length(module.postgresql) == 0,
      length(module.monitor) == 0,
    ])
    error_message = "Data stores must remain opt-in and disabled by default."
  }
}

run "all_services_enabled" {
  command = plan

  variables {
    deploy_cosmosdb                   = true
    deploy_storage_account            = true
    deploy_keyvault                   = true
    deploy_postgresql                 = true
    deploy_monitor_workspace          = true
    postgresql_administrator_password = "Mock-Passw0rd-Only"
  }

  assert {
    condition = alltrue([
      length(module.cosmosdb) == 1,
      output.storage_account_name == "stazuredatastotest1234",
      length(module.keyvault) == 1,
      length(module.postgresql) == 1,
      length(module.monitor) == 1,
    ])
    error_message = "Each deploy flag must create its data store with the generated name."
  }
}
