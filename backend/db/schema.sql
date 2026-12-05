-- VIN.AI PostgreSQL / SQLite Compatible Core Schema

CREATE TABLE IF NOT EXISTS unified_users (
    id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    phone TEXT,
    email TEXT,
    profile_type TEXT NOT NULL DEFAULT 'b2c',
    company_name TEXT,
    inn TEXT,
    city TEXT NOT NULL DEFAULT 'moskva',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS channel_identities (
    id TEXT PRIMARY KEY,
    unified_user_id TEXT NOT NULL,
    channel TEXT NOT NULL,
    external_user_id TEXT NOT NULL,
    linked_at TEXT NOT NULL,
    UNIQUE(channel, external_user_id)
);

CREATE TABLE IF NOT EXISTS vehicles (
    id TEXT PRIMARY KEY,
    unified_user_id TEXT NOT NULL,
    vehicle_type TEXT NOT NULL,
    brand TEXT NOT NULL,
    model TEXT NOT NULL,
    year INTEGER NOT NULL,
    vin_or_frame TEXT NOT NULL,
    plate TEXT,
    engine TEXT,
    axle_system TEXT,
    mileage_km INTEGER NOT NULL DEFAULT 0,
    fleet_name TEXT,
    history_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_sessions (
    id TEXT PRIMARY KEY,
    unified_user_id TEXT NOT NULL,
    channel TEXT NOT NULL,
    vehicle_type TEXT NOT NULL,
    profile_type TEXT NOT NULL,
    city TEXT NOT NULL,
    query_text TEXT NOT NULL,
    decoded_vehicle_json TEXT NOT NULL,
    carts_json TEXT NOT NULL,
    mcp_trace_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id TEXT PRIMARY KEY,
    unified_user_id TEXT NOT NULL,
    channel TEXT NOT NULL,
    profile_type TEXT NOT NULL,
    vehicle_type TEXT NOT NULL,
    vehicle_label TEXT NOT NULL,
    city TEXT NOT NULL,
    cart_tier TEXT NOT NULL,
    items_json TEXT NOT NULL,
    total_rub INTEGER NOT NULL,
    delivery_method TEXT NOT NULL,
    delivery_eta TEXT NOT NULL,
    delivery_status TEXT NOT NULL,
    payment_id TEXT,
    payment_method TEXT NOT NULL,
    payment_status TEXT NOT NULL,
    edo_doc_number TEXT,
    tracking_code TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS payments (
    payment_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    idempotence_key TEXT UNIQUE NOT NULL,
    amount_rub INTEGER NOT NULL,
    payment_method TEXT NOT NULL,
    status TEXT NOT NULL,
    confirmation_url TEXT,
    sbp_qr_data TEXT,
    receipt_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS push_devices (
    id TEXT PRIMARY KEY,
    unified_user_id TEXT NOT NULL,
    platform TEXT NOT NULL,
    device_token TEXT NOT NULL,
    device_model TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS zero_stock_queries (
    id TEXT PRIMARY KEY,
    city TEXT NOT NULL,
    vehicle_type TEXT NOT NULL,
    oem_number TEXT NOT NULL,
    part_name TEXT NOT NULL,
    requests_count INTEGER NOT NULL DEFAULT 1,
    avg_check_rub INTEGER NOT NULL DEFAULT 0,
    recommended_action TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sto_payment_links (
    link_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    payment_id TEXT NOT NULL,
    unified_user_id TEXT NOT NULL,
    sto_company_name TEXT NOT NULL,
    client_name TEXT NOT NULL,
    client_phone TEXT NOT NULL,
    vehicle_label TEXT NOT NULL,
    wholesale_amount_rub INTEGER NOT NULL,
    markup_percent REAL NOT NULL,
    labor_cost_rub INTEGER NOT NULL DEFAULT 0,
    sto_profit_rub INTEGER NOT NULL,
    client_total_rub INTEGER NOT NULL,
    public_items_json TEXT NOT NULL,
    sbp_qr_data TEXT,
    installments_per_part_rub INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS autopay_subscriptions (
    id TEXT PRIMARY KEY,
    unified_user_id TEXT NOT NULL,
    vehicle_label TEXT NOT NULL,
    vin_or_frame TEXT NOT NULL,
    title TEXT NOT NULL,
    interval_days INTEGER NOT NULL DEFAULT 90,
    amount_rub INTEGER NOT NULL,
    payment_method_id TEXT NOT NULL,
    items_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'active',
    next_charge_at TEXT NOT NULL,
    last_order_id TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS supplier_pricelist_cache (
    id TEXT PRIMARY KEY,
    supplier TEXT NOT NULL,
    city TEXT NOT NULL,
    brand TEXT NOT NULL,
    article_norm TEXT NOT NULL,
    part_name TEXT NOT NULL,
    price_rub INTEGER NOT NULL,
    stock_qty INTEGER NOT NULL,
    delivery_hours REAL NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tenant_settings (
    id TEXT PRIMARY KEY,
    company_name TEXT NOT NULL,
    inn TEXT NOT NULL,
    ogrnip TEXT NOT NULL,
    city TEXT NOT NULL DEFAULT 'moskva',
    b2b_markup_pct REAL NOT NULL DEFAULT 8.0,
    b2c_markup_pct REAL NOT NULL DEFAULT 14.0,
    min_profit_rub INTEGER NOT NULL DEFAULT 400,
    yookassa_mcp_url TEXT NOT NULL DEFAULT 'https://mcp.yookassa.ru',
    llm_provider TEXT NOT NULL DEFAULT 'deterministic',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS order_csi_reviews (
    order_id TEXT PRIMARY KEY,
    unified_user_id TEXT NOT NULL,
    rating INTEGER NOT NULL,
    comment TEXT,
    issue_type TEXT,
    escalated INTEGER NOT NULL DEFAULT 0,
    bonus_awarded_rub INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS loyalty_ledger (
    id TEXT PRIMARY KEY,
    unified_user_id TEXT NOT NULL,
    order_id TEXT,
    delta_points INTEGER NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);
