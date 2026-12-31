mock_provider "google" {
  override_during = plan

  mock_resource "google_service_account" {
    defaults = {
      id    = "projects/template-terraform/serviceAccounts/github-actions@template-terraform.iam.gserviceaccount.com"
      name  = "projects/template-terraform/serviceAccounts/github-actions@template-terraform.iam.gserviceaccount.com"
      email = "github-actions@template-terraform.iam.gserviceaccount.com"
    }
  }
}

run "plans_federation_with_defaults" {
  command = plan

  assert {
    condition = alltrue([
      output.project_id == "template-terraform",
      output.workload_identity_pool_id == "github-actions",
      output.service_account_email == "github-actions@template-terraform.iam.gserviceaccount.com",
    ])
    error_message = "The default plan must create the workload identity pool and service account."
  }
}
