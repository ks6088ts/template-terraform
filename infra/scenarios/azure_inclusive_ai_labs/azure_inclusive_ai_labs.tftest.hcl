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

run "postgresql_disabled_by_default" {
  command = plan

  assert {
    condition = alltrue([
      output.resource_group_name == "rg-azureinclusiveailab-test1234",
      output.ollama_storage_account_name == "stazureincollamatest1234",
      length(module.postgresql) == 0,
      output.postgresql_server_fqdn == "",
      nonsensitive(output.chatlog_dsn) == "",
      !output.ollama_external_enabled,
    ])
    error_message = "Without PostgreSQL the plan must omit the server and chat log DSN."
  }
}

run "postgresql_with_entra_authentication" {
  command = plan

  variables {
    postgresql_enabled = true
  }

  assert {
    condition = alltrue([
      length(module.postgresql) == 1,
      length(azurerm_postgresql_flexible_server_active_directory_administrator.chatlog) == 1,
    ])
    error_message = "Entra authentication must create the PostgreSQL directory administrator."
  }
}
