from base64 import b64decode
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient
from httpx import ReadTimeout
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.transaction import Transaction
from solders.transaction_status import TransactionConfirmationStatus
from spl.token.instructions import decode_freeze_account, decode_thaw_account, decode_transfer_checked, get_associated_token_address

import app.api.v1.endpoints.vault as endpoints
import app.services.vault_service as vault
from app.core.config import settings
from app.main import app
from app.repositories.vault_repository import VaultRecord


class MemoryVaultRepository:
    def __init__(self):
        self.records = {}
        self.department_id = uuid4()
        self.recommendation_id = uuid4()

    def find(self, key):
        return self.records.get(key)

    def reserve(self, key, values):
        return self.records.setdefault(key, VaultRecord(id=key, created_at=datetime.now(timezone.utc), **values))

    def settle(self, record, values):
        updated = VaultRecord.model_validate({**record.model_dump(), **values})
        self.records[record.id] = updated
        return updated

    def list(self, department_id, limit, offset):
        records = [r for r in self.records.values() if department_id is None or r.department_id == department_id]
        return records[offset:offset + limit]

    def department_exists(self, department_id):
        return department_id == self.department_id

    def recommendation_belongs_to(self, recommendation_id, department_id):
        return recommendation_id == self.recommendation_id and self.department_exists(department_id)


class SimulatedRPC:
    def __init__(self, repository):
        self.repository = repository
        self.sent = []
        self.statuses = {}
        self.height = 1
        self.timeout = False

    def get_latest_blockhash(self, **kwargs):
        return SimpleNamespace(value=SimpleNamespace(blockhash=Hash.default(), last_valid_block_height=50))

    def get_fee_for_message(self, message, **kwargs):
        return SimpleNamespace(value=5000)

    def get_signature_statuses(self, signatures, **kwargs):
        return SimpleNamespace(value=[self.statuses.get(str(sig)) for sig in signatures])

    def get_block_height(self, **kwargs):
        return SimpleNamespace(value=self.height)

    def send_raw_transaction(self, wire, **kwargs):
        signed = Transaction.from_bytes(wire)
        assert any(b64decode(record.signed_transaction) == wire for record in self.repository.records.values())
        signed.verify()
        self.sent.append(signed)
        if self.timeout:
            raise ReadTimeout("uncertain result")

    def finalize(self, signature):
        self.statuses[signature] = SimpleNamespace(confirmation_status=TransactionConfirmationStatus.Finalized, err=None)


def unpack_instructions(transaction):
    message = transaction.message
    return [
        Instruction(
            message.account_keys[item.program_id_index], item.data,
            [AccountMeta(message.account_keys[index], False, False) for index in item.accounts],
        )
        for item in message.instructions
    ]


def test_vault_persists_before_send_and_reuses_signature(monkeypatch):
    repo = MemoryVaultRepository()
    rpc = SimulatedRPC(repo)
    payer, savings, mint = Keypair(), Keypair().pubkey(), Keypair().pubkey()
    addresses = [get_associated_token_address(owner, mint) for owner in (payer.pubkey(), savings)]
    frozen = False

    def snapshots(*_):
        return (
            vault.WalletSnapshot(payer.pubkey(), addresses[0], 1000000000, 500000000, frozen),
            vault.WalletSnapshot(savings, addresses[1], 0, 0, frozen),
        )

    monkeypatch.setattr(vault, 'configured_wallets', lambda: (payer, savings))
    monkeypatch.setattr(vault, 'configured_mint', lambda: mint)
    monkeypatch.setattr(vault, 'connect_devnet', lambda: rpc)
    monkeypatch.setattr(vault, 'wallet_snapshots', snapshots)
    monkeypatch.setattr(endpoints, 'VaultService', lambda: vault.VaultService(repo))
    monkeypatch.setattr(settings, 'ADMIN_API_KEY', 'test-key')
    client = TestClient(app, headers={'X-Admin-Key': 'test-key'})
    body = {
        'department_id': str(repo.department_id), 'recommendation_id': str(repo.recommendation_id),
        'idempotency_key': str(uuid4()), 'confirmed': True, 'amount': '0.200001',
    }
    assert client.post('/api/v1/vault/transfer', json={**body, 'confirmed': False}).status_code == 422
    assert client.post('/api/v1/vault/transfer', json={**body, 'recommendation_id': str(uuid4())}).status_code == 422
    assert not repo.records

    rpc.timeout = True
    first = client.post('/api/v1/vault/transfer', json=body)
    assert first.status_code == 202
    tx = first.json()
    signature = tx['solana_tx']
    assert signature == tx['tx_signature']
    assert tx['explorer_url'] == f'https://explorer.solana.com/tx/{signature}?cluster=devnet'
    assert tx['amount'] == '0.200001'
    assert 'signed_transaction' not in tx
    transfer = decode_transfer_checked(unpack_instructions(rpc.sent[0])[0])
    assert (transfer.source, transfer.dest, transfer.amount) == (*addresses, 200001)

    assert client.post('/api/v1/vault/transfer', json={**body, 'amount': '0.25'}).status_code == 409
    retry = client.post('/api/v1/vault/transfer', json={**body, 'amount': '0.2000010'})
    assert retry.status_code == 202 and retry.json()['solana_tx'] == signature
    assert bytes(rpc.sent[0]) == bytes(rpc.sent[1])

    rpc.timeout = False
    rpc.finalize(signature)
    history = client.get('/api/v1/vault/transactions', params={'department_id': str(repo.department_id)}).json()
    assert history[0]['status'] == 'confirmed'
    assert client.post('/api/v1/vault/transfer', json=body).json() == history[0]
    assert len(rpc.sent) == 2

    another = client.post('/api/v1/vault/transfer', json={**body, 'idempotency_key': str(uuid4())}).json()
    assert another['solana_tx'] != signature

    freeze_body = {
        'department_id': str(repo.department_id), 'idempotency_key': str(uuid4()),
        'confirmed': True, 'freeze': True, 'reason': 'emergency',
    }
    freeze = client.post('/api/v1/vault/freeze', json=freeze_body)
    assert freeze.status_code == 202
    assert [decode_freeze_account(ix).account for ix in unpack_instructions(rpc.sent[-1])[:2]] == addresses
    rpc.finalize(freeze.json()['solana_tx'])
    frozen = True
    assert client.post('/api/v1/vault/freeze', json=freeze_body).json()['frozen'] is True
    assert client.post('/api/v1/vault/freeze', json={**freeze_body, 'reason': 'changed'}).status_code == 409
    assert client.post('/api/v1/vault/transfer', json={**body, 'idempotency_key': str(uuid4())}).status_code == 409
    balance = client.get('/api/v1/vault/balance').json()
    assert (balance['balance'], balance['sol_balance'], balance['frozen']) == ('500.000000', '1.000000000', True)
    assert balance['savings']['sol_balance'] == '0.000000000'

    thaw_body = {**freeze_body, 'idempotency_key': str(uuid4()), 'freeze': False}
    assert client.post('/api/v1/vault/freeze', json=thaw_body).status_code == 202
    assert [decode_thaw_account(ix).account for ix in unpack_instructions(rpc.sent[-1])[:2]] == addresses
    sends = len(rpc.sent)
    rpc.height = 51
    assert client.post('/api/v1/vault/freeze', json=thaw_body).json()['status'] == 'failed'
    assert len(rpc.sent) == sends
