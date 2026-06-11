"""
Azure Authentication Helper Module.

Provides centralized credential management for DataPilot Azure Functions.
Supports two authentication strategies:
- Production: DefaultAzureCredential (Managed Identity, environment variables, etc.)
- Development: ClientSecretCredential (explicit service principal credentials)

The strategy is selected based on the ENVIRONMENT environment variable.
Tokens are cached with a 5-minute expiry buffer to minimize token acquisition calls.
"""

import os
import time
import logging
from typing import Optional

from azure.identity import DefaultAzureCredential, ClientSecretCredential

logger = logging.getLogger(__name__)

# ADF management scope
ADF_SCOPE = "https://management.azure.com/.default"


class AzureAuthHelper:
    """
    Centralized Azure authentication helper with credential caching.

    Uses class-level caching to avoid repeated credential instantiation
    and token acquisition across function invocations within the same
    host process.

    Auth Strategy:
        - If ENVIRONMENT == 'development': Uses ClientSecretCredential
          with explicit tenant, client ID, and secret from env vars.
        - Otherwise: Uses DefaultAzureCredential which supports
          Managed Identity, environment credentials, Azure CLI, etc.

    Token Caching:
        Tokens are cached and reused until 5 minutes before expiry.
        This avoids unnecessary token acquisition calls while ensuring
        tokens are refreshed before they expire.
    """

    _credential: Optional[object] = None
    _token_cache: dict = {}
    _TOKEN_EXPIRY_BUFFER_SECONDS = 300  # 5 minutes

    @classmethod
    def get_credential(cls):
        """
        Get or create the Azure credential instance.

        Returns:
            DefaultAzureCredential or ClientSecretCredential depending
            on the ENVIRONMENT environment variable.

        Raises:
            ValueError: If development mode is selected but required
                environment variables are missing.
        """
        if cls._credential is not None:
            return cls._credential

        environment = os.environ.get("ENVIRONMENT", "production").lower()

        if environment == "development":
            tenant_id = os.environ.get("AZURE_TENANT_ID")
            client_id = os.environ.get("AZURE_CLIENT_ID")
            client_secret = os.environ.get("AZURE_CLIENT_SECRET")

            if not all([tenant_id, client_id, client_secret]):
                raise ValueError(
                    "Development mode requires AZURE_TENANT_ID, "
                    "AZURE_CLIENT_ID, and AZURE_CLIENT_SECRET environment variables."
                )

            cls._credential = ClientSecretCredential(
                tenant_id=tenant_id,
                client_id=client_id,
                client_secret=client_secret,
            )
            logger.info("Initialized ClientSecretCredential for development environment.")
        else:
            cls._credential = DefaultAzureCredential()
            logger.info("Initialized DefaultAzureCredential for production environment.")

        return cls._credential

    @classmethod
    def get_token(cls, scope: str = ADF_SCOPE) -> str:
        """
        Acquire a Bearer token string for the given scope.

        Tokens are cached and reused until 5 minutes before their expiry.
        If the cached token is still valid, it is returned immediately.

        Args:
            scope: The OAuth2 scope to acquire a token for.
                   Defaults to Azure Management API scope.

        Returns:
            A Bearer token string suitable for use in Authorization headers.

        Raises:
            Exception: If token acquisition fails due to credential issues
                or network errors.
        """
        now = time.time()

        # Check cache
        if scope in cls._token_cache:
            cached_token, expiry_time = cls._token_cache[scope]
            if now < (expiry_time - cls._TOKEN_EXPIRY_BUFFER_SECONDS):
                logger.debug("Using cached token for scope: %s", scope)
                return cached_token

        # Acquire new token
        try:
            credential = cls.get_credential()
            token = credential.get_token(scope)
            cls._token_cache[scope] = (token.token, token.expires_on)
            logger.info(
                "Acquired new token for scope: %s (expires in %d seconds)",
                scope,
                int(token.expires_on - now),
            )
            return token.token
        except Exception as e:
            logger.error("Failed to acquire token for scope %s: %s", scope, str(e))
            raise

    @classmethod
    def get_auth_header(cls, scope: str = ADF_SCOPE) -> dict:
        """
        Get a complete Authorization header dictionary.

        Args:
            scope: The OAuth2 scope to acquire a token for.

        Returns:
            Dictionary with 'Authorization' key containing 'Bearer <token>'.
        """
        token = cls.get_token(scope)
        return {"Authorization": f"Bearer {token}"}

    @classmethod
    def reset(cls):
        """
        Reset cached credentials and tokens.

        Useful for testing or when credentials need to be refreshed
        due to rotation or configuration changes.
        """
        cls._credential = None
        cls._token_cache = {}
        logger.info("Auth cache reset.")
