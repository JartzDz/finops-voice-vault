-- The existing unique UUID constraint arbitrates reservations across workers.
-- Keep the canonical request and the exact signed wire transaction together.
alter table public.vault_transactions
    alter column amount type numeric,
    add column request_payload jsonb,
    add column signed_transaction text,
    add column last_valid_block_height bigint,
    add constraint vault_signed_request_complete check (
        request_payload is null or (
            jsonb_typeof(request_payload) = 'object'
            and signed_transaction is not null
            and last_valid_block_height is not null
            and last_valid_block_height >= 0
            and tx_signature is not null
        )
    );

notify pgrst, 'reload schema';
