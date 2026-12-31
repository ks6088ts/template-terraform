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

  mock_resource "random_password" {
    defaults = {
      result = "Mock-Generated#1"
    }
  }
}

run "generates_administrator_password_by_default" {
  command = plan

  assert {
    condition = alltrue([
      output.resource_group_name == "rg-azurepostgresql-test1234",
      output.postgresql_administrator_password == "Mock-Generated#1",
    ])
    error_message = "The default plan must use the generated name and administrator password."
  }
}

run "prefers_the_supplied_password" {
  command = plan

  variables {
    administrator_password = "Mock-Supplied#1"
  }

  assert {
    condition     = output.postgresql_administrator_password == "Mock-Supplied#1"
    error_message = "A supplied administrator password must override the generated one."
  }
}
