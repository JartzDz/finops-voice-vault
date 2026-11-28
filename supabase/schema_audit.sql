-- Read-only compatibility audit for Supabase SQL Editor; no data changes.
-- Review output and redact any sensitive policy expressions before sharing.
select c.relname as table_name, c.relrowsecurity as rls_enabled, c.relforcerowsecurity as force_rls
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public' and c.relname in ('departments','focus_cost_usage','resource_metrics','recommendations','vault_transactions')
order by c.relname;

select table_name, column_name, data_type, is_nullable, column_default
from information_schema.columns
where table_schema = 'public' and table_name in ('departments','focus_cost_usage','resource_metrics','recommendations','vault_transactions')
order by table_name, ordinal_position;

select t.relname as table_name, con.conname, con.contype, pg_get_constraintdef(con.oid) as definition
from pg_constraint con join pg_class t on t.oid = con.conrelid join pg_namespace n on n.oid = t.relnamespace
where n.nspname = 'public' and t.relname in ('departments','focus_cost_usage','resource_metrics','recommendations','vault_transactions')
order by table_name, con.conname;

select tablename, indexname, indexdef from pg_indexes
where schemaname = 'public' and tablename in ('departments','focus_cost_usage','resource_metrics','recommendations','vault_transactions')
order by tablename, indexname;

select tablename, policyname, permissive, roles, cmd, qual, with_check from pg_policies
where schemaname = 'public' and tablename in ('departments','focus_cost_usage','resource_metrics','recommendations','vault_transactions')
order by tablename, policyname;

select deduplication_key, count(*) as duplicates from public.recommendations
group by deduplication_key having count(*) > 1 or deduplication_key is null;
