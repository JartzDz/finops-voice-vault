-- Fresh installations only. Existing installations require the compatibility review in docs/database.md.
create extension if not exists pgcrypto;
create table public.departments (
 id uuid primary key default gen_random_uuid(), name text not null unique,
 monthly_budget numeric(16,2) not null check (monthly_budget >= 0), created_at timestamptz not null default now()
);
create table public.focus_cost_usage (
 id uuid primary key default gen_random_uuid(), department_id uuid not null references public.departments(id),
 provider_name text not null, service_name text not null, service_category text not null,
 resource_id text not null, resource_name text, region_id text, billing_currency text not null default 'USD',
 billed_cost numeric(16,2) not null, effective_cost numeric(16,2) not null,
 consumed_quantity numeric, consumed_unit text, billing_period_start timestamptz not null,
 billing_period_end timestamptz not null, charge_period_start timestamptz not null,
 charge_period_end timestamptz not null, is_synthetic boolean not null default true,
 created_at timestamptz not null default now(),
 check (billing_period_end > billing_period_start), check (charge_period_end > charge_period_start)
);
create table public.resource_metrics (
 id uuid primary key default gen_random_uuid(), cost_usage_id uuid not null references public.focus_cost_usage(id),
 cpu_utilization numeric check (cpu_utilization between 0 and 100), is_attached boolean,
 observed_at timestamptz not null default now(), unique (cost_usage_id, observed_at)
);
create table public.recommendations (
 id uuid primary key default gen_random_uuid(), department_id uuid not null references public.departments(id),
 cost_usage_id uuid references public.focus_cost_usage(id),
 recommendation_type text not null check (recommendation_type in ('underutilized_compute','orphan_resource','cost_anomaly','budget_exceeded')),
 description text not null, estimated_monthly_savings numeric(16,2) not null default 0 check (estimated_monthly_savings >= 0),
 severity text not null check (severity in ('low','medium','high')),
 status text not null default 'pending' check (status in ('pending','approved','applied','rejected')),
 period_start timestamptz not null, deduplication_key text not null unique, created_at timestamptz not null default now()
);
create table public.vault_transactions (
 id uuid primary key default gen_random_uuid(), department_id uuid not null references public.departments(id),
 recommendation_id uuid references public.recommendations(id),
 action text not null check (action in ('transfer','freeze','unfreeze','deposit')),
 amount numeric not null default 0 check (amount >= 0), source_wallet text, destination_wallet text,
 idempotency_key uuid not null default gen_random_uuid() unique,
 tx_signature text unique, explorer_url text, status text not null default 'pending' check (status in ('pending','confirmed','failed')),
 created_at timestamptz not null default now(), confirmed_at timestamptz, error_message text
);
create index focus_cost_period_idx on public.focus_cost_usage (billing_period_start, department_id);
create index metrics_cost_idx on public.resource_metrics (cost_usage_id, observed_at);
create index recommendations_period_idx on public.recommendations (period_start, department_id);
create index vault_department_idx on public.vault_transactions (department_id, created_at);
alter table public.departments enable row level security;
alter table public.focus_cost_usage enable row level security;
alter table public.resource_metrics enable row level security;
alter table public.recommendations enable row level security;
alter table public.vault_transactions enable row level security;
-- No public policies: backend service role bypasses RLS. Never expose its key.
insert into public.departments (name, monthly_budget) values
 ('Engineering',1500),('Data & AI',2000),('Operations',1000),('Product',800);
