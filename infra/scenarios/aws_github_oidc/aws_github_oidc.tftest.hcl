mock_provider "aws" {
  override_during = plan

  mock_data "aws_caller_identity" {
    defaults = {
      account_id = "123456789012"
    }
  }

  mock_resource "aws_iam_openid_connect_provider" {
    defaults = {
      arn = "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com"
    }
  }

  mock_resource "aws_iam_role" {
    defaults = {
      arn = "arn:aws:iam::123456789012:role/GitHubActionsRole"
    }
  }
}

run "plans_role_with_defaults" {
  command = plan

  assert {
    condition = alltrue([
      output.aws_account_id == "123456789012",
      output.oidc_provider_url == "https://token.actions.githubusercontent.com",
      output.role_name == "GitHubActionsRole",
    ])
    error_message = "The default plan must create the GitHub OIDC provider and role."
  }
}
