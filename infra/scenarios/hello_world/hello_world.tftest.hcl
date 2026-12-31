mock_provider "random" {}

run "uses_default_byte_length" {
  command = plan

  assert {
    condition     = random_id.hello_world.byte_length == 8
    error_message = "The default random ID must be 8 bytes long."
  }
}

run "accepts_custom_byte_length" {
  command = plan

  variables {
    byte_length = 16
  }

  assert {
    condition     = random_id.hello_world.byte_length == 16
    error_message = "byte_length must be passed to the random ID."
  }
}
