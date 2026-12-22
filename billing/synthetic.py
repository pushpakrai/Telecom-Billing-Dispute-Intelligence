"""Deterministic fixture generation; not actual carrier, LERG or NECA data."""
from random import Random
from datetime import date, timedelta


def expected_cents(rate_micros, units):
    # USD microdollars -> cents, half up. Never use floating point for money.
    return (rate_micros * units + 5000) // 10000


def generate(connection, records=100000, vendors=24, seed=42):
    if not 1 <= records <= 2_000_000 or not 1 <= vendors <= 100:
        raise ValueError("Records must be 1–2M and vendors 1–100")
    rng = Random(seed)
    vendor_ids = [f"V{i:03d}" for i in range(1, vendors+1)]
    services = ["VOICE", "TOLL", "TRANSIT"]
    zones = ["ZONE-A", "ZONE-B", "ZONE-C"]
    routes = [(f"REF-{i+1:03d}", zone, f"Fictional route {i+1}") for i, zone in enumerate(zones)]
    rates = {}
    contracts = []
    for vendor in vendor_ids:
        for service in services:
            for zone in zones:
                for period, start, end in [(0,"2026-01-01","2026-03-01"),(1,"2026-03-01","2026-05-01")]:
                    rate = rng.randrange(5000, 100001, 500)
                    rates[vendor,service,zone,period] = rate
                    contracts.append((f"C{len(contracts)+1:05d}",vendor,service,zone,start,end,rate))
    with connection:
        connection.execute("DELETE FROM invoice_lines")
        connection.execute("DELETE FROM contracts")
        connection.execute("DELETE FROM route_reference")
        connection.executemany("INSERT INTO contracts VALUES(?,?,?,?,?,?,?)",contracts)
        connection.executemany("INSERT INTO route_reference VALUES(?,?,?)",routes)
        previous_clean = None
        def lines():
            nonlocal previous_clean
            for i in range(records):
                vendor, service = rng.choice(vendor_ids), rng.choice(services)
                code, zone, _ = rng.choice(routes)
                day = date(2026,1,1) + timedelta(days=rng.randrange(120))
                units = rng.randint(100,10000)
                rate = rates[vendor,service,zone,int(day >= date(2026,3,1))]
                expected = expected_cents(rate,units)
                billed, label = expected, "OK"
                ref = f"CHG-{i+1:08d}"
                invoice = f"{vendor}-{day:%Y%m}-{i//25:05d}"
                dice = rng.random()
                if dice < .055:
                    billed += rng.randint(2,5000)
                    label = "OVERBILL"
                elif dice < .075:
                    billed -= min(billed, rng.randint(2,2000))
                    label = "UNDERBILL" if expected-billed > 1 else "OK"
                elif dice < .09:
                    code, label = "UNKNOWN-REF", "MISSING_ROUTE"
                elif dice < .105:
                    service, label = "UNKNOWN-SERVICE", "MISSING_CONTRACT"
                elif dice < .12 and previous_clean:
                    vendor,invoice,ref,service,code,day,units,billed = previous_clean
                    label = "DUPLICATE"
                elif dice < .135:
                    units = rng.randint(50000,100000)
                    billed = expected_cents(rate,units)
                    label = "VOLUME_OUTLIER"
                row = (f"L{i+1:08d}",vendor,invoice,ref,service,code,str(day),units,billed,label)
                if label == "OK":
                    previous_clean = row[1:9]
                yield row
        connection.executemany("INSERT INTO invoice_lines VALUES(?,?,?,?,?,?,?,?,?,?)",lines())
    return {"records": records, "vendors": vendors, "seed": seed, "dataset": "synthetic"}
