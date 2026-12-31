plugin "terraform" {
  enabled = true
  preset  = "all"
}

# Scenarios pin the providers of the modules they call, even without using them directly.
rule "terraform_unused_required_providers" {
  enabled = false
}
