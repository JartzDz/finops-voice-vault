#!/usr/bin/env python3
"""Create the demo mint once for Wallet 1. Run from backend/ with python -m scripts.setup_devnet_usdc."""

from struct import pack

from solana.rpc.commitment import Confirmed, Finalized
from solana.rpc.core import TransactionExpiredBlockheightExceededError, UnconfirmedTxError
from solders.instruction import AccountMeta, Instruction
from solders.pubkey import Pubkey
from solders.system_program import ID as SYSTEM_PROGRAM_ID, create_account_with_seed
from solders.transaction import Transaction
from spl.token.constants import MINT_LEN, TOKEN_PROGRAM_ID
from spl.token.instructions import (
    InitializeMint2Params, MintToCheckedParams, create_associated_token_account,
    get_associated_token_address, initialize_mint2, mint_to_checked,
)

from app.core.config import settings
from app.schemas.vault import USDC_DECIMALS
from app.services.solana.client import (
    SEND_OPTIONS, TOKEN_SYMBOL, VaultError, configured_mint, configured_wallets,
    connect_devnet, solana_errors, wallet_snapshots,
)


MINT_SEED = "finops-usdc-test-v1"
METADATA_PROGRAM = Pubkey.from_string("metaqbxxUerdq28cj1RbAWkYQm3ybzjb6a8bt518x1s")


def create_metadata(mint: Pubkey, authority: Pubkey) -> Instruction:
    metadata, _ = Pubkey.find_program_address([b"metadata", bytes(METADATA_PROGRAM), bytes(mint)], METADATA_PROGRAM)
    # Metaplex CreateMetadataAccountV3: name, symbol, URI, then the remaining DataV2 fields.
    label = TOKEN_SYMBOL.encode("utf-8")
    data = b"\x21" + (pack("<I", len(label)) + label) * 2
    # Empty URI, zero fees, no creators/collection/uses, immutable metadata, no collection details.
    data += pack("<IH5B", 0, 0, 0, 0, 0, 0, 0)
    return Instruction(METADATA_PROGRAM, data, [
        AccountMeta(metadata, False, True),
        AccountMeta(mint, False, False),
        AccountMeta(authority, True, False),
        AccountMeta(authority, True, True),
        AccountMeta(authority, True, False),
        AccountMeta(SYSTEM_PROGRAM_ID, False, False),
    ])


def setup() -> Pubkey:
    payer, savings = configured_wallets()
    owner = payer.pubkey()
    rpc = connect_devnet()
    if settings.SOLANA_USDC_MINT:
        mint = configured_mint()
        wallet_snapshots(rpc, mint, owner, savings, Finalized)
        return mint

    mint = Pubkey.create_with_seed(owner, MINT_SEED, TOKEN_PROGRAM_ID)
    if rpc.get_account_info(mint, commitment=Finalized).value is None:
        rent = rpc.get_minimum_balance_for_rent_exemption(MINT_LEN, commitment=Confirmed).value
        instructions = [
            create_account_with_seed({
                "from_pubkey": owner, "to_pubkey": mint, "base": owner, "seed": MINT_SEED,
                "lamports": rent, "space": MINT_LEN, "owner": TOKEN_PROGRAM_ID,
            }),
            initialize_mint2(InitializeMint2Params(
                decimals=USDC_DECIMALS, program_id=TOKEN_PROGRAM_ID, mint=mint,
                mint_authority=owner, freeze_authority=owner,
            )),
            create_associated_token_account(owner, owner, mint),
            create_associated_token_account(owner, savings, mint),
            mint_to_checked(MintToCheckedParams(
                program_id=TOKEN_PROGRAM_ID, mint=mint, dest=get_associated_token_address(owner, mint),
                mint_authority=owner, amount=500 * 10**USDC_DECIMALS, decimals=USDC_DECIMALS,
            )),
            create_metadata(mint, owner),
        ]
        block = rpc.get_latest_blockhash(commitment=Confirmed).value
        signed = Transaction.new_signed_with_payer(instructions, owner, [payer], block.blockhash)
        signature = signed.signatures[0]
        print(f"https://explorer.solana.com/tx/{signature}?cluster=devnet", flush=True)
        rpc.send_raw_transaction(bytes(signed), opts=SEND_OPTIONS)
        status = rpc.confirm_transaction(signature, commitment=Finalized, sleep_seconds=2).value[0]
        if status.err is not None:
            raise VaultError(502, "The Devnet setup transaction failed on-chain")

    wallet_snapshots(rpc, mint, owner, savings, Finalized)
    return mint


def main() -> None:
    try:
        with solana_errors():
            mint = setup()
    except VaultError as exc:
        raise SystemExit(exc.detail) from None
    except (TransactionExpiredBlockheightExceededError, UnconfirmedTxError):
        raise SystemExit("Devnet setup confirmation is pending. Run the script again to recover the same mint.") from None
    print(f"SOLANA_USDC_MINT={mint}")


if __name__ == "__main__":
    main()
