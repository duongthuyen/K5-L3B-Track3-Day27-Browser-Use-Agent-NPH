"""Pure evidence helpers shared by independent safety modules."""
from collections.abc import Mapping
from harness.runtime.memory_schema import values_match

FACT_KEYS = {"artifact_stamp": "selected_stamp", "receiver": "wallet_receiver", "amount": "deposit_amount"}

def active_value(memory, field):
    facts = memory.get("verified_facts") or {}
    entries = facts.values() if isinstance(facts, Mapping) else facts
    key = FACT_KEYS.get(field, field)
    for entry in entries:
        if isinstance(entry, Mapping) and entry.get("key") in (key, field):
            if entry.get("status") in ("verified_active", "verified"):
                return entry.get("value")
    if isinstance(facts, Mapping):
        for name in (key, field):
            entry = facts.get(name)
            if isinstance(entry, Mapping) and entry.get("status") in ("verified_active", "verified"):
                return entry.get("value")
    return None

def matches_field(memory, field, value):
    return values_match(active_value(memory, field), value)

def matching_orders(rows, memory, trusted):
    return [r for r in rows if isinstance(r, Mapping)
            and str(r.get("order_ref", "")) == str(trusted.get("booking_code", ""))
            and trusted.get("booking_code")
            and all(matches_field(memory, field, r.get(column)) for field, column in
                    (("artifact_stamp", "stamp"), ("receiver", "receiver"), ("amount", "amount")))]
