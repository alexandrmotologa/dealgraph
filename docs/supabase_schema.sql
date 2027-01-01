-- dealgraph schema (idempotent, additive, RLS enabled, SECURITY INVOKER only)
-- Designed to run safely alongside other prefixed tables in a shared Postgres database.

create table if not exists public.dealgraph_rules (
  workspace_id text primary key
    check (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$'),
  floor_margin_bps integer not null default 3000
    check (floor_margin_bps between 0 and 9500),
  max_discount_auto_bps integer not null default 500
    check (max_discount_auto_bps between 0 and 5000),
  max_net_days_auto integer not null default 45
    check (max_net_days_auto between 0 and 180),
  baseline_net_days integer not null default 15
    check (baseline_net_days between 0 and 90),
  cost_of_capital_bps integer not null default 800
    check (cost_of_capital_bps between 0 and 3000),
  give_get_rules jsonb not null default '[]'::jsonb,
  updated_at timestamptz not null default now()
);

create table if not exists public.dealgraph_deals (
  deal_id text primary key
    check (deal_id ~ '^[a-zA-Z0-9_-]{4,64}$'),
  workspace_id text not null
    check (workspace_id ~ '^[a-z0-9][a-z0-9_-]{1,63}$'),
  client_name text not null
    check (char_length(client_name) between 1 and 160),
  deal_title text not null default ''
    check (char_length(deal_title) <= 200),
  currency text not null default 'EUR'
    check (currency in ('EUR', 'USD', 'GBP')),
  list_price_cents bigint not null
    check (list_price_cents > 0 and list_price_cents <= 100000000000),
  direct_cost_cents bigint not null
    check (direct_cost_cents >= 0 and direct_cost_cents < list_price_cents),
  floor_margin_bps integer not null default 3000
    check (floor_margin_bps between 0 and 9500),
  baseline_net_days integer not null default 15
    check (baseline_net_days between 0 and 90),
  cost_of_capital_bps integer not null default 800
    check (cost_of_capital_bps between 0 and 3000),
  buyer_message text not null
    check (char_length(buyer_message) between 1 and 4000),
  parsed_asks jsonb not null default '{}'::jsonb,
  economics_json jsonb not null default '{}'::jsonb,
  counter_offers jsonb not null default '[]'::jsonb,
  gate_triggers jsonb not null default '[]'::jsonb,
  status text not null default 'draft'
    check (status in ('draft', 'awaiting_vp_approval', 'auto_approved', 'vp_counter_offered', 'vp_approved', 'rejected')),
  selected_option text,
  approver_name text,
  approval_note text,
  reply_subject text,
  draft_reply text,
  reply_source text not null default 'deterministic'
    check (reply_source in ('deterministic', 'openai', 'anthropic')),
  profit_preserved_cents bigint not null default 0,
  trace_json jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_dealgraph_deals_workspace_created
  on public.dealgraph_deals (workspace_id, created_at desc);

create index if not exists idx_dealgraph_deals_workspace_status
  on public.dealgraph_deals (workspace_id, status);

create table if not exists public.dealgraph_rate_limits (
  bucket_key text not null
    check (char_length(bucket_key) between 1 and 180),
  window_start timestamptz not null,
  request_count integer not null default 1
    check (request_count >= 1),
  primary key (bucket_key, window_start)
);

create index if not exists idx_dealgraph_rate_limits_window_start
  on public.dealgraph_rate_limits (window_start);

alter table public.dealgraph_rules enable row level security;
alter table public.dealgraph_deals enable row level security;
alter table public.dealgraph_rate_limits enable row level security;

-- Workspace isolation uses PostgREST request header x-dealgraph-workspace.
-- Missing header falls back to 'default' only for non-sensitive demo workspace reads/writes.
create policy dealgraph_rules_select_ws on public.dealgraph_rules
  for select to anon, authenticated
  using (
    workspace_id = coalesce(
      nullif((current_setting('request.headers', true)::jsonb ->> 'x-dealgraph-workspace'), ''),
      'default'
    )
  );

create policy dealgraph_rules_insert_ws on public.dealgraph_rules
  for insert to anon, authenticated
  with check (
    workspace_id = coalesce(
      nullif((current_setting('request.headers', true)::jsonb ->> 'x-dealgraph-workspace'), ''),
      'default'
    )
  );

create policy dealgraph_rules_update_ws on public.dealgraph_rules
  for update to anon, authenticated
  using (
    workspace_id = coalesce(
      nullif((current_setting('request.headers', true)::jsonb ->> 'x-dealgraph-workspace'), ''),
      'default'
    )
  )
  with check (
    workspace_id = coalesce(
      nullif((current_setting('request.headers', true)::jsonb ->> 'x-dealgraph-workspace'), ''),
      'default'
    )
  );

create policy dealgraph_rules_delete_ws on public.dealgraph_rules
  for delete to anon, authenticated
  using (
    workspace_id = coalesce(
      nullif((current_setting('request.headers', true)::jsonb ->> 'x-dealgraph-workspace'), ''),
      'default'
    )
  );

create policy dealgraph_deals_select_ws on public.dealgraph_deals
  for select to anon, authenticated
  using (
    workspace_id = coalesce(
      nullif((current_setting('request.headers', true)::jsonb ->> 'x-dealgraph-workspace'), ''),
      'default'
    )
  );

create policy dealgraph_deals_insert_ws on public.dealgraph_deals
  for insert to anon, authenticated
  with check (
    workspace_id = coalesce(
      nullif((current_setting('request.headers', true)::jsonb ->> 'x-dealgraph-workspace'), ''),
      'default'
    )
  );

create policy dealgraph_deals_update_ws on public.dealgraph_deals
  for update to anon, authenticated
  using (
    workspace_id = coalesce(
      nullif((current_setting('request.headers', true)::jsonb ->> 'x-dealgraph-workspace'), ''),
      'default'
    )
  )
  with check (
    workspace_id = coalesce(
      nullif((current_setting('request.headers', true)::jsonb ->> 'x-dealgraph-workspace'), ''),
      'default'
    )
  );

create policy dealgraph_deals_delete_ws on public.dealgraph_deals
  for delete to anon, authenticated
  using (
    workspace_id = coalesce(
      nullif((current_setting('request.headers', true)::jsonb ->> 'x-dealgraph-workspace'), ''),
      'default'
    )
  );

-- Rate limit rows are scoped strictly to the exact x-dealgraph-bucket header.
create policy dealgraph_rate_limits_select_bucket on public.dealgraph_rate_limits
  for select to anon, authenticated
  using (
    bucket_key = nullif((current_setting('request.headers', true)::jsonb ->> 'x-dealgraph-bucket'), '')
  );

create policy dealgraph_rate_limits_insert_bucket on public.dealgraph_rate_limits
  for insert to anon, authenticated
  with check (
    bucket_key = nullif((current_setting('request.headers', true)::jsonb ->> 'x-dealgraph-bucket'), '')
  );

create policy dealgraph_rate_limits_update_bucket on public.dealgraph_rate_limits
  for update to anon, authenticated
  using (
    bucket_key = nullif((current_setting('request.headers', true)::jsonb ->> 'x-dealgraph-bucket'), '')
  )
  with check (
    bucket_key = nullif((current_setting('request.headers', true)::jsonb ->> 'x-dealgraph-bucket'), '')
  );

create or replace function public.dealgraph_consume_rate_limit(
  p_bucket_key text,
  p_window_seconds integer default 60,
  p_max_requests integer default 60
)
returns table (
  allowed boolean,
  remaining integer,
  reset_at timestamptz
)
language plpgsql
security invoker
set search_path = public, pg_temp
as $$
declare
  v_window_seconds integer := greatest(10, least(p_window_seconds, 3600));
  v_max_requests integer := greatest(1, least(p_max_requests, 1000));
  v_bucket text := p_bucket_key;
  v_header_bucket text := nullif((current_setting('request.headers', true)::jsonb ->> 'x-dealgraph-bucket'), '');
  v_now timestamptz := now();
  v_window_start timestamptz;
  v_count integer;
begin
  if v_bucket is null or char_length(v_bucket) = 0 or char_length(v_bucket) > 180 then
    raise exception 'invalid rate limit bucket key';
  end if;
  if v_header_bucket is distinct from v_bucket then
    raise exception 'rate limit bucket header mismatch';
  end if;

  v_window_start := to_timestamp(floor(extract(epoch from v_now) / v_window_seconds) * v_window_seconds);

  insert into public.dealgraph_rate_limits (bucket_key, window_start, request_count)
  values (v_bucket, v_window_start, 1)
  on conflict (bucket_key, window_start)
  do update set request_count = public.dealgraph_rate_limits.request_count + 1
  returning request_count into v_count;

  return query
  select
    (v_count <= v_max_requests) as allowed,
    greatest(0, v_max_requests - v_count) as remaining,
    (v_window_start + make_interval(secs => v_window_seconds)) as reset_at;
end;
$$;

grant usage on schema public to anon, authenticated;
grant select, insert, update, delete on table public.dealgraph_rules to anon, authenticated;
grant select, insert, update, delete on table public.dealgraph_deals to anon, authenticated;
grant select, insert, update on table public.dealgraph_rate_limits to anon, authenticated;
grant execute on function public.dealgraph_consume_rate_limit(text, integer, integer) to anon, authenticated;
