mock_provider "azurerm" {
  override_during = plan

  mock_data "azurerm_subscription" {
    defaults = {
      id = "/subscriptions/00000000-0000-0000-0000-000000000003"
    }
  }
}

mock_provider "azuread" {
  override_during = plan

  mock_data "azuread_client_config" {
    defaults = {
      object_id = "00000000-0000-0000-0000-000000000002"
      tenant_id = "00000000-0000-0000-0000-000000000004"
    }
  }

  mock_data "azuread_application_published_app_ids" {
    defaults = {
      result = {
        MicrosoftGraph = "00000003-0000-0000-c000-000000000000"
      }
    }
  }

  mock_data "azuread_service_principal" {
    defaults = {
      app_role_ids = {
        "Application.Read.All" = "00000000-0000-0000-0000-000000000005"
      }
    }
  }

  mock_resource "azuread_application" {
    defaults = {
      id        = "/applications/00000000-0000-0000-0000-000000000006"
      client_id = "00000000-0000-0000-0000-000000000007"
      object_id = "00000000-0000-0000-0000-000000000006"
    }
  }

  mock_resource "azuread_service_principal" {
    defaults = {
      id        = "/servicePrincipals/00000000-0000-0000-0000-000000000008"
      object_id = "00000000-0000-0000-0000-000000000008"
    }
  }
}

run "federates_only_the_configured_environment" {
  command = plan

  assert {
    condition = alltrue([
      azuread_application_federated_identity_credential.this.subject == "repo:ks6088ts/template-terraform:environment:dev",
      azurerm_role_assignment.this.scope == "/subscriptions/00000000-0000-0000-0000-000000000003",
      azurerm_role_assignment.this.role_definition_name == "Contributor",
      length(azuread_application.this.required_resource_access) == 0,
    ])
    error_message = "The default plan must trust only the dev environment and request no Graph permissions."
  }
}

run "requests_configured_graph_permissions" {
  command = plan

  variables {
    resource_access_permissions = [{
      resource_access_permission_name = "Application.Read.All"
      type                            = "Role"
    }]
  }

  assert {
    condition     = one(one(azuread_application.this.required_resource_access).resource_access).id == "00000000-0000-0000-0000-000000000005"
    error_message = "Graph permissions must resolve to the application role ID."
  }
}
