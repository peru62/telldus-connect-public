"""Consistent default names; registry remains responsible for uniqueness."""
import re
import unicodedata

def device_name(name):
    return str(name)

def object_id(*parts):
    text = "_".join(str(part) for part in parts)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return "telldus_connect_" + (re.sub(r"[^a-z0-9]+", "_", text).strip("_") or "unnamed")


def switch_object_id(cloud_id):
    return object_id(f"device{cloud_id}")


def sensor_object_id(cloud_id, measurement_key):
    name, scale = measurement_key
    # Keep identity independent of display names and unit/classification changes.
    label = "temperature" if name == "temp" else name
    parts = [f"sensor{cloud_id}", label]
    if scale not in ("", "0"):
        parts.append(f"scale{scale}")
    return object_id(*parts)


def gateway_object_id(cloud_id):
    return object_id(f"client{cloud_id}", "online")


def changed_device_name(row, current_name):
    name = row.get("name")
    if not isinstance(name, str) or not name.strip():
        return None
    proposed = device_name(name)
    return proposed if proposed != current_name else None
