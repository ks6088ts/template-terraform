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

# Provider mocks leave the computed kubelet_identity block empty, which the ACR role
# assignment indexes. Replace the module so the rest of the scenario can be planned.
override_module {
  target = module.kubernetes_service
  outputs = {
    name = "aks-mock"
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

run "plans_cluster_with_defaults" {
  command = plan

  assert {
    condition = alltrue([
      output.resource_group_name == "rg-azurekubernetesplayground-test1234",
      output.acr_name == "crazurekubernetesplaygroundtest1234",
    ])
    error_message = "The default plan must create the resource group and registry with the generated names."
  }
}

run "rejects_unknown_network_plugin" {
  command = plan

  variables {
    network_plugin = "none"
  }

  expect_failures = [var.network_plugin]
}
