"""Exercise the fresh-install migration and concurrent deduplication in disposable PostgreSQL.

Requires Docker and a local postgres:17-alpine image; never connects to Supabase.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
from uuid import uuid4

MIGRATION = Path(__file__).resolve().parents[2] / 'supabase/migrations/202611270001_initial.sql'
CONTAINER = f'finops-migration-test-{uuid4().hex[:12]}'


def docker(*args: str, input_text: str | None = None) -> str:
    result = subprocess.run(['docker', *args], input=input_text, text=True, check=True, capture_output=True)
    return result.stdout.strip()


def sql(statement: str) -> str:
    return docker('exec', '-i', CONTAINER, 'psql', '-U', 'postgres', '-d', 'finops_test', '-v', 'ON_ERROR_STOP=1', '-At', input_text=statement)


def main() -> None:
    try:
        docker('run', '-d', '--rm', '--name', CONTAINER, '-e', 'POSTGRES_PASSWORD=temporary-test-only', '-e', 'POSTGRES_DB=finops_test', 'postgres:17-alpine')
        # pg_isready may succeed just before PostgreSQL's initialization has finished;
        # docker exec can fail briefly while the container starts.
        import time
        for _ in range(60):
            try:
                if sql('select 1') == '1':
                    break
            except subprocess.CalledProcessError:
                time.sleep(0.5)
        else:
            raise RuntimeError('PostgreSQL did not become ready')
        sql(MIGRATION.read_text())
        sql((MIGRATION.parents[1] / 'schema_audit.sql').read_text())
        assert sql("select count(*) from public.departments") == '4'
        assert sql("select count(*) from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and c.relname in ('departments','focus_cost_usage','resource_metrics','recommendations','vault_transactions') and c.relrowsecurity") == '5'
        statement = """insert into public.recommendations
            (department_id,recommendation_type,description,estimated_monthly_savings,severity,status,period_start,deduplication_key)
            select id,'budget_exceeded','original',0,'high','approved','2026-11-01T00:00:00Z','concurrent-november'
            from public.departments where name='Engineering'
            on conflict (deduplication_key) do nothing;"""
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda _: sql(statement), range(20)))
        first = sql("select id || ':' || status || ':' || description from public.recommendations where deduplication_key='concurrent-november'")
        assert first.endswith(':approved:original')
        assert sql("select count(*) from public.recommendations where deduplication_key='concurrent-november'") == '1'
        sql(statement.replace("'original'", "'replacement'").replace("'approved'", "'pending'"))
        assert sql("select id || ':' || status || ':' || description from public.recommendations where deduplication_key='concurrent-november'") == first
        sql(statement.replace('concurrent-november', 'concurrent-december').replace('2026-11-01', '2026-12-01'))
        assert sql("select count(*) from public.recommendations where deduplication_key like 'concurrent-%'") == '2'
        print('PASS: fresh migration, four budgets, five RLS tables, 20 concurrent inserts, preserved UUID/status/values, separate periods')
    finally:
        subprocess.run(['docker', 'stop', CONTAINER], text=True, capture_output=True, check=False)


if __name__ == '__main__':
    main()
