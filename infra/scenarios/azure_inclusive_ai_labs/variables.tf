variable "name" {
  description = "Specifies the base name for resources"
  type        = string
  default     = "azureinclusiveailabs"
}

variable "location" {
  description = "Azure region for resources"
  type        = string
  default     = "japaneast"
}

variable "tags" {
  description = "Tags to apply to resources"
  type        = map(string)
  default = {
    scenario        = "azure_inclusive_ai_labs"
    owner           = "ks6088ts"
    SecurityControl = "Ignore"
    CostControl     = "Ignore"
  }
}

# -----------------------------------------------------------------------------
# PostgreSQL Settings
# -----------------------------------------------------------------------------

variable "postgresql_administrator_login" {
  description = "Administrator login for PostgreSQL Flexible Server"
  type        = string
  default     = "psqladmin"
}

variable "postgresql_administrator_password" {
  description = "Administrator password for PostgreSQL Flexible Server. Required (must be non-empty) when chatlog_auth_mode is \"password\"; can be left unset when chatlog_auth_mode is \"entra\"."
  type        = string
  sensitive   = true
  default     = null

  validation {
    condition     = var.chatlog_auth_mode != "password" || (var.postgresql_administrator_password != null && length(trimspace(var.postgresql_administrator_password)) > 0)
    error_message = "postgresql_administrator_password must be set (non-empty) when chatlog_auth_mode is \"password\"."
  }
}

variable "postgresql_database_name" {
  description = "Database name for chatlog"
  type        = string
  default     = "chatlog"
}

variable "postgresql_sku_name" {
  description = "SKU name for PostgreSQL Flexible Server"
  type        = string
  default     = "B_Standard_B1ms"
}

variable "postgresql_version" {
  description = "PostgreSQL version"
  type        = string
  default     = "17"
}

variable "chatlog_auth_mode" {
  description = "Authentication mode for chatlog connection. Defaults to \"entra\" (passwordless / Microsoft Entra ID). Set to \"password\" to use the PostgreSQL administrator password instead."
  type        = string
  default     = "entra"

  validation {
    condition     = contains(["password", "entra"], var.chatlog_auth_mode)
    error_message = "chatlog_auth_mode must be either password or entra."
  }
}

variable "chatlog_enabled" {
  description = "Enable chatlog feature for application. Defaults to false. Requires postgresql_enabled = true."
  type        = bool
  default     = false

  validation {
    condition     = var.chatlog_enabled == false || var.postgresql_enabled == true
    error_message = "chatlog_enabled = true requires postgresql_enabled = true."
  }
}

variable "postgresql_enabled" {
  description = "Provision the PostgreSQL Flexible Server (and related chatlog DB / configuration / Entra admin). Defaults to false to avoid creating the resource unless explicitly opted-in."
  type        = bool
  default     = false
}

variable "tenant_id" {
  description = "Entra tenant ID used for PostgreSQL authentication (defaults to current Azure client tenant if empty)"
  type        = string
  default     = ""
}

# -----------------------------------------------------------------------------
# azure_inclusive_ai_labs Container Settings
# -----------------------------------------------------------------------------

variable "azure_inclusive_ai_labs_image" {
  description = "Docker Hub image for azure_inclusive_ai_labs"
  type        = string
  default     = "ks6088ts/inclusive-ai-labs:latest"
}

variable "azure_inclusive_ai_labs_cpu" {
  description = "CPU cores allocated to azure_inclusive_ai_labs container"
  type        = number
  default     = 2.0

  validation {
    condition     = contains([0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0], var.azure_inclusive_ai_labs_cpu)
    error_message = "CPU must be one of: 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0."
  }
}

variable "azure_inclusive_ai_labs_memory" {
  description = "Memory allocated to azure_inclusive_ai_labs container"
  type        = string
  default     = "4Gi"

  validation {
    condition     = can(regex("^[0-9]+(\\.[0-9]+)?Gi$", var.azure_inclusive_ai_labs_memory))
    error_message = "Memory must be in format like '0.5Gi', '1Gi', '2Gi'."
  }
}

variable "azure_inclusive_ai_labs_min_replicas" {
  description = "Minimum number of replicas for azure_inclusive_ai_labs"
  type        = number
  default     = 1

  validation {
    condition     = var.azure_inclusive_ai_labs_min_replicas >= 0 && var.azure_inclusive_ai_labs_min_replicas <= 300
    error_message = "Minimum replicas must be between 0 and 300."
  }
}

variable "azure_inclusive_ai_labs_max_replicas" {
  description = "Maximum number of replicas for azure_inclusive_ai_labs"
  type        = number
  default     = 3

  validation {
    condition     = var.azure_inclusive_ai_labs_max_replicas >= 1 && var.azure_inclusive_ai_labs_max_replicas <= 300
    error_message = "Maximum replicas must be between 1 and 300."
  }
}

# -----------------------------------------------------------------------------
# voicevox Container Settings
# -----------------------------------------------------------------------------

variable "voicevox_image" {
  description = "Docker Hub image for voicevox"
  type        = string
  default     = "voicevox/voicevox_engine:cpu-ubuntu20.04-latest"
}

variable "voicevox_cpu" {
  description = "CPU cores allocated to voicevox container"
  type        = number
  default     = 2.0

  validation {
    condition     = contains([0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0], var.voicevox_cpu)
    error_message = "CPU must be one of: 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0."
  }
}

variable "voicevox_memory" {
  description = "Memory allocated to voicevox container"
  type        = string
  default     = "4Gi"

  validation {
    condition     = can(regex("^[0-9]+(\\.[0-9]+)?Gi$", var.voicevox_memory))
    error_message = "Memory must be in format like '0.5Gi', '1Gi', '2Gi'."
  }
}

variable "voicevox_min_replicas" {
  description = "Minimum number of replicas for voicevox"
  type        = number
  default     = 1

  validation {
    condition     = var.voicevox_min_replicas >= 0 && var.voicevox_min_replicas <= 300
    error_message = "Minimum replicas must be between 0 and 300."
  }
}

variable "voicevox_max_replicas" {
  description = "Maximum number of replicas for voicevox"
  type        = number
  default     = 3

  validation {
    condition     = var.voicevox_max_replicas >= 1 && var.voicevox_max_replicas <= 300
    error_message = "Maximum replicas must be between 1 and 300."
  }
}

# -----------------------------------------------------------------------------
# Ollama Container Settings
# -----------------------------------------------------------------------------

variable "ollama_image" {
  description = "Docker Hub image for Ollama"
  type        = string
  default     = "ollama/ollama:latest"
}

variable "ollama_model" {
  description = "Ollama model to pull on startup"
  type        = string
  default     = "gemma3:270m"
}

variable "ollama_cpu" {
  description = "CPU cores allocated to Ollama container"
  type        = number
  default     = 2.0

  validation {
    condition     = contains([0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0], var.ollama_cpu)
    error_message = "CPU must be one of: 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0."
  }
}

variable "ollama_memory" {
  description = "Memory allocated to Ollama container"
  type        = string
  default     = "4Gi"

  validation {
    condition     = can(regex("^[0-9]+(\\.[0-9]+)?Gi$", var.ollama_memory))
    error_message = "Memory must be in format like '0.5Gi', '1Gi', '2Gi'."
  }
}

variable "ollama_min_replicas" {
  description = "Minimum number of replicas for Ollama"
  type        = number
  default     = 1

  validation {
    condition     = var.ollama_min_replicas >= 0 && var.ollama_min_replicas <= 300
    error_message = "Minimum replicas must be between 0 and 300."
  }
}

variable "ollama_max_replicas" {
  description = "Maximum number of replicas for Ollama"
  type        = number
  default     = 1

  validation {
    condition     = var.ollama_max_replicas >= 1 && var.ollama_max_replicas <= 300
    error_message = "Maximum replicas must be between 1 and 300."
  }
}

variable "ollama_storage_quota_gb" {
  description = "Storage quota in GB for Ollama Azure File Share"
  type        = number
  default     = 10

  validation {
    condition     = var.ollama_storage_quota_gb >= 1 && var.ollama_storage_quota_gb <= 5120
    error_message = "Storage quota must be between 1 and 5120 GB."
  }
}

variable "ollama_external_enabled" {
  description = "Whether Ollama should be accessible externally (true) or internally only (false)"
  type        = bool
  default     = false
}

# -----------------------------------------------------------------------------
# Application Environment Variables
# -----------------------------------------------------------------------------

variable "project_name" {
  description = "Project name for the application"
  type        = string
  default     = "azure_inclusive_ai_labs"
}

variable "project_log_level" {
  description = "Log level for the application"
  type        = string
  default     = "INFO"
}

variable "api_host" {
  description = "API server host"
  type        = string
  default     = "0.0.0.0"
}

variable "api_port" {
  description = "API server port"
  type        = number
  default     = 8000
}

variable "cors_origins" {
  description = "Comma-separated list of allowed CORS origins"
  type        = string
  default     = "[\"*\"]"
}

# GenAI Settings
variable "genai_default_provider" {
  description = "Default GenAI provider"
  type        = string
  default     = "ollama"
}

variable "genai_azure_openai_endpoint" {
  description = "Azure OpenAI endpoint URL"
  type        = string
  default     = ""
}

variable "genai_azure_openai_api_key" {
  description = "Azure OpenAI API key"
  type        = string
  sensitive   = true
  default     = "api_key"
}

variable "genai_azure_openai_deployment_name" {
  description = "Azure OpenAI deployment name"
  type        = string
  default     = "gpt-4o"
}

variable "genai_azure_openai_api_version" {
  description = "Azure OpenAI API version"
  type        = string
  default     = "2024-02-15-preview"
}

variable "genai_system_prompt" {
  description = "System prompt for the GenAI provider"
  type        = string
  default     = "You are a helpful assistant."
}

# STT Settings
variable "stt_default_provider" {
  description = "Default STT provider"
  type        = string
  default     = "whisper"
}

variable "stt_whisper_model_size" {
  description = "Whisper model size"
  type        = string
  default     = "small"
}

variable "stt_whisper_device" {
  description = "Whisper device (cpu/cuda)"
  type        = string
  default     = "cpu"
}

variable "stt_whisper_compute_type" {
  description = "Whisper compute type"
  type        = string
  default     = "int8"
}

variable "stt_hf_home" {
  description = "Hugging Face cache directory for STT models"
  type        = string
  default     = ""
}

# TTS Settings
variable "tts_default_provider" {
  description = "Default TTS provider"
  type        = string
  default     = "voicevox"
}

variable "tts_default_voice" {
  description = "Default TTS voice"
  type        = string
  default     = "en_US-lessac-medium"
}

variable "tts_voicevox_default_speaker" {
  description = "Default voicevox speaker ID"
  type        = string
  default     = "1"
}

variable "tts_voicevox_timeout" {
  description = "Voicevox request timeout in seconds"
  type        = string
  default     = "30.0"
}

variable "tts_piper_voices_dir" {
  description = "Directory for storing Piper voice models"
  type        = string
  default     = ""
}

# -----------------------------------------------------------------------------
# GitHub Copilot Settings
# -----------------------------------------------------------------------------

variable "github_copilot_auth_mode" {
  description = "GitHub Copilot authentication mode"
  type        = string
  default     = "byok"
}

variable "github_copilot_byok_profile" {
  description = "GitHub Copilot BYOK profile"
  type        = string
  default     = "azure-openai"
}

variable "github_copilot_azure_openai_model" {
  description = "GitHub Copilot Azure OpenAI model"
  type        = string
  default     = "gpt-5"
}

variable "github_copilot_azure_openai_endpoint" {
  description = "GitHub Copilot Azure OpenAI endpoint URL"
  type        = string
  default     = "https://msfoundry99999.openai.azure.com/openai/"
}

variable "github_copilot_azure_openai_api_key" {
  description = "GitHub Copilot Azure OpenAI API key"
  type        = string
  sensitive   = true
  default     = "api_key"
}

variable "github_copilot_azure_openai_api_version" {
  description = "GitHub Copilot Azure OpenAI API version"
  type        = string
  default     = "2024-10-21"
}
