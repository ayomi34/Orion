"""Secure API key storage using keyring (Windows Credential Manager)."""

import keyring
import keyring.errors

SERVICE_NAME = "Orion"

PROVIDERS = {
    "openai": "OpenAI",
    "gemini": "Google Gemini",
    "openrouter": "OpenRouter",
}


def save_api_key(provider: str, api_key: str) -> bool:
    try:
        keyring.set_password(SERVICE_NAME, provider, api_key)
        return True
    except Exception as e:
        print(f"[credentials] Failed to save key: {e}")
        return False


def get_api_key(provider: str) -> str | None:
    try:
        return keyring.get_password(SERVICE_NAME, provider)
    except Exception:
        return None


def delete_api_key(provider: str) -> bool:
    try:
        keyring.delete_password(SERVICE_NAME, provider)
        return True
    except keyring.errors.PasswordDeleteError:
        return False
    except Exception:
        return False


def has_api_key(provider: str) -> bool:
    return bool(get_api_key(provider))
