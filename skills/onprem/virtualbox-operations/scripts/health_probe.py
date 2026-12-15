"""Read-only Linux sampler. Sent over SSH on stdin, with no guest installation."""
import json
import os
from pathlib import Path
import shutil
import socket
import sys
import time
import uuid


def identity(expected, macs):
    try:
        actual = uuid.UUID(Path("/sys/class/dmi/id/product_uuid").read_text().strip())
    except OSError:
        # DMI normally requires root. Compare a configured NIC without escalating.
        for path in Path("/sys/class/net").glob("*/address"):
            if path.read_text().strip().replace(":", "").lower() in macs:
                return "NIC MAC"
        raise ValueError("No matching guest NIC")
    if uuid.UUID(expected) not in (actual, uuid.UUID(bytes_le=actual.bytes)):
        raise ValueError("Guest UUID mismatch")
    return "DMI UUID"


def cpu():
    lines = Path("/proc/stat").read_text().splitlines()
    ticks = list(map(int, lines[0].split()[1:9]))
    return ticks, sum(line.startswith("cpu") for line in lines) - 1


def memory():
    fields = {row.split(":")[0]: int(row.split()[1]) for row in Path("/proc/meminfo").read_text().splitlines()}
    return tuple(fields[k] for k in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree"))


def disks():
    devices = {}
    for line in Path("/proc/diskstats").read_text().splitlines():
        fields = line.split()
        name = fields[2]
        if name.startswith(("loop", "ram", "sr", "zram", "dm-", "md")):
            continue
        if (Path("/sys/block") / name).is_dir():
            devices[name] = list(map(int, fields[3:14]))
    usage = shutil.disk_usage("/")
    return devices, usage


def network():
    result = {}
    for line in Path("/proc/net/dev").read_text().splitlines()[2:]:
        name, values = line.split(":")
        if name.strip() != "lo":
            result[name.strip()] = list(map(int, values.split()))
    return result


READERS = {"CPU": cpu, "Memory": memory, "Disk": disks, "Network": network}


def rates(section, before, after, seconds):
    if section == "CPU":
        ticks = [b-a for a, b in zip(before[0], after[0])]
        total = sum(ticks)
        if total <= 0 or min(ticks) < 0:
            return
        yield "Online CPUs", "CPUs", after[1]
        yield "CPU busy", "%", 100 * (total - ticks[3] - ticks[4]) / total
        yield "I/O wait", "%", 100 * ticks[4] / total
        yield "Steal", "%", 100 * ticks[7] / total
    elif section == "Memory":
        total, available, swap, free = after
        yield "RAM used", "%", 100 * (total - available) / total
        yield "RAM available", "GiB", available / 2**20
        yield "RAM total", "GiB", total / 2**20
        yield "Swap used", "GiB", (swap - free) / 2**20
        yield "Swap total", "GiB", swap / 2**20
    else:
        if section == "Disk":
            before, after, usage = before[0], after[0], after[1]
            yield "Root filesystem used", "%", 100 * usage.used / usage.total
            yield "Root filesystem free", "GiB", usage.free / 2**30
        for name in sorted(before.keys() & after.keys()):
            delta = [b-a for a, b in zip(before[name], after[name])]
            if section == "Network":
                if min(delta) < 0:
                    continue
                yield name + " RX", "Mbit/s", delta[0] * 8 / seconds / 1e6
                yield name + " TX", "Mbit/s", delta[8] * 8 / seconds / 1e6
                yield name + " errors", "events/s", (delta[2]+delta[10]) / seconds
                yield name + " drops", "events/s", (delta[3]+delta[11]) / seconds
            else:
                # Field 8 is a gauge (in-flight requests), not a cumulative counter.
                if min(delta[:8] + delta[9:]) < 0:
                    continue
                yield name + " busy", "%", min(100, delta[9] / (10 * seconds))
                for offset, operation in ((0, " read"), (4, " write")):
                    count = delta[offset]
                    yield name + operation, "MiB/s", delta[offset+2] / 2048 / seconds
                    yield name + operation, "IOPS", count / seconds
                    if count:
                        yield name + operation + " await", "ms", delta[offset+3] / count


def sample(groups, intervals=5):
    rows, errors, previous = {}, set(), {}
    for step in range(intervals + 1):
        if step:
            time.sleep(1)
        for group in groups:
            if group in errors:
                continue
            try:
                current = READERS[group]()
                now = time.monotonic()
                if step:
                    last, when = previous[group]
                    for label, unit, value in rates(group, last, current, now - when):
                        rows.setdefault((group, label, unit), []).append(value)
                previous[group] = current, now
            except (OSError, ValueError, IndexError, KeyError, ZeroDivisionError):
                errors.add(group)
    for group in groups:
        if not any(key[0] == group for key in rows):
            errors.add(group)
    return {"name": socket.gethostname(), "rows": [[*key, values] for key, values in rows.items()],
            "errors": sorted(errors)}


if __name__ == "__main__":
    try:
        match = identity(sys.argv[1], sys.argv[2].split(","))
    except (OSError, ValueError):
        sys.exit(42)
    groups = sys.argv[3].split(",") if sys.argv[3] != "-" else []
    print(json.dumps(dict(sample(groups, 5 if groups else 0), match=match)))
