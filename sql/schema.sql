PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS contracts (
    contract_id TEXT PRIMARY KEY,
    vendor TEXT NOT NULL,
    service TEXT NOT NULL,
    rate_zone TEXT NOT NULL,
    effective_from TEXT NOT NULL,
    effective_to TEXT NOT NULL,
    unit_rate_micros INTEGER NOT NULL CHECK(unit_rate_micros >= 0),
    CHECK(effective_from < effective_to)
);
CREATE INDEX IF NOT EXISTS contract_match ON contracts(vendor, service, rate_zone, effective_from, effective_to);
CREATE TABLE IF NOT EXISTS route_reference (
    route_code TEXT PRIMARY KEY,
    rate_zone TEXT NOT NULL,
    description TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS invoice_lines (
    line_id TEXT PRIMARY KEY,
    vendor TEXT NOT NULL,
    invoice_no TEXT NOT NULL,
    charge_ref TEXT NOT NULL,
    service TEXT NOT NULL,
    route_code TEXT NOT NULL,
    service_date TEXT NOT NULL,
    units INTEGER NOT NULL CHECK(units > 0 AND units <= 10000000),
    billed_cents INTEGER NOT NULL CHECK(billed_cents >= 0 AND billed_cents <= 100000000000),
    expected_label TEXT NOT NULL DEFAULT 'UNKNOWN'
);
CREATE INDEX IF NOT EXISTS line_charge ON invoice_lines(vendor, charge_ref, line_id);
CREATE INDEX IF NOT EXISTS line_vendor ON invoice_lines(vendor, service_date);
