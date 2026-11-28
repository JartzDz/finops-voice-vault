import json
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urlsplit

from httpx import HTTPError, InvalidURL
from solana.exceptions import SolanaRpcException
from solana.rpc.api import Client
from solana.rpc.commitment import Commitment, Confirmed
from solana.rpc.core import RPCException
from solana.rpc.types import TxOpts
from solders.errors import SerdeJSONError
from solders.keypair import Keypair
from solders.pubkey import Pubkey
from solders.system_program import ID as SYSTEM_PROGRAM_ID
from spl.token._layouts import ACCOUNT_LAYOUT, MINT_LAYOUT
from spl.token.constants import TOKEN_PROGRAM_ID
from spl.token.instructions import get_associated_token_address

from app.core.config import settings
from app.schemas.vault import USDC_DECIMALS


DEVNET_GENESIS = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
TOKEN_SYMBOL = "USDC-Test"
SEND_OPTIONS = TxOpts(skip_confirmation=True, preflight_commitment=Confirmed, max_retries=3)


class VaultError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@contextmanager
def solana_errors():
    try:
        yield
    except (SolanaRpcException, RPCException, HTTPError, InvalidURL, SerdeJSONError) as exc:
        raise VaultError(502, "Solana Devnet RPC request failed") from exc


@lru_cache(maxsize=4)
def rpc_client(endpoint: str) -> Client:
    return Client(endpoint, commitment=Confirmed, timeout=8)


def connect_devnet() -> Client:
    endpoint = settings.SOLANA_RPC_URL
    try:
        url = urlsplit(endpoint)
    except ValueError:
        raise VaultError(503, "Invalid Solana RPC configuration") from None
    if url.scheme != "https" or not url.hostname:
        raise VaultError(503, "Configure a Solana Devnet HTTPS RPC endpoint")
    with solana_errors():
        rpc = rpc_client(endpoint)
        if str(rpc.get_genesis_hash().value) != DEVNET_GENESIS:
            raise VaultError(503, "The configured Solana RPC must point to Devnet")
    return rpc


def configured_wallets() -> tuple[Keypair, Pubkey]:
    secret = settings.SOLANA_VAULT_PRIVATE_KEY.get_secret_value().strip()
    try:
        if secret.startswith("["):
            payer = Keypair.from_bytes(bytes(json.loads(secret)))
        else:
            payer = Keypair.from_base58_string(secret)
        savings = Pubkey.from_string(settings.SOLANA_SAVINGS_PUBLIC_KEY.strip())
    except (TypeError, ValueError, OverflowError):
        raise VaultError(503, "Configure valid Solana vault and savings keys") from None
    if savings == payer.pubkey() or not savings.is_on_curve():
        raise VaultError(503, "The savings wallet must be a distinct Solana wallet")
    return payer, savings


def configured_mint() -> Pubkey:
    try:
        return Pubkey.from_string(settings.SOLANA_USDC_MINT.strip())
    except ValueError:
        raise VaultError(503, "Configure SOLANA_USDC_MINT for the Devnet vault") from None


@dataclass(frozen=True)
class WalletSnapshot:
    owner: Pubkey
    token_account: Pubkey
    lamports: int
    token_units: int
    frozen: bool


def wallet_snapshots(
    rpc: Client, mint: Pubkey, vault: Pubkey, savings: Pubkey, commitment: Commitment,
) -> tuple[WalletSnapshot, WalletSnapshot]:
    vault_ata = get_associated_token_address(vault, mint)
    savings_ata = get_associated_token_address(savings, mint)
    with solana_errors():
        mint_account, vault_sol, savings_sol, vault_token, savings_token = rpc.get_multiple_accounts(
            [mint, vault, savings, vault_ata, savings_ata], commitment=commitment,
        ).value

    if mint_account is None or mint_account.owner != TOKEN_PROGRAM_ID or len(mint_account.data) != MINT_LAYOUT.sizeof():
        raise VaultError(503, "Configured USDC-Test mint is missing or is not an SPL mint")
    data = MINT_LAYOUT.parse(mint_account.data)
    if not data.is_initialized or data.decimals != USDC_DECIMALS:
        raise VaultError(503, "USDC-Test must be an initialized SPL mint with 6 decimals")
    if data.freeze_authority_option != 1 or data.freeze_authority != bytes(vault):
        raise VaultError(503, "Wallet 1 must be the freeze authority for USDC-Test")
    if vault_sol is not None and (vault_sol.owner != SYSTEM_PROGRAM_ID or vault_sol.data):
        raise VaultError(503, "Wallet 1 must be a Solana system account")

    def snapshot(owner, address, sol_account, token_account):
        if token_account is None:
            raise VaultError(503, "A configured USDC-Test associated token account is missing")
        if token_account.owner != TOKEN_PROGRAM_ID or len(token_account.data) != ACCOUNT_LAYOUT.sizeof():
            raise VaultError(503, "Invalid USDC-Test associated token account program")
        token = ACCOUNT_LAYOUT.parse(token_account.data)
        if token.owner != bytes(owner) or token.mint != bytes(mint) or token.state not in (1, 2):
            raise VaultError(503, "Invalid USDC-Test associated token account owner, mint or state")
        return WalletSnapshot(owner, address, sol_account.lamports if sol_account else 0, token.amount, token.state == 2)

    return snapshot(vault, vault_ata, vault_sol, vault_token), snapshot(savings, savings_ata, savings_sol, savings_token)
