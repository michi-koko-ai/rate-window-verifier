"""Project the relevant counters from one Miko incident collector report."""
from datetime import datetime, timezone
import re


def obj(value):
    if not isinstance(value, dict):
        raise ValueError("expected an object in Miko report")
    return value


def array(value):
    if not isinstance(value, list):
        raise ValueError("expected an array in Miko report")
    return value


def strings(value):
    values = array(value)
    if any(not isinstance(item, str) for item in values):
        raise ValueError("expected textual gap reasons")
    return values


def integer(value):
    if type(value) is not int or not 0 <= value <= 2**53 - 1:
        raise ValueError("invalid Miko counter")
    return value


def millis(text):
    if not isinstance(text, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z", text):
        raise ValueError("expected canonical Miko UTC timestamp")
    delta = datetime.fromisoformat(text[:-1] + "+00:00") - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return (delta.days * 86400 + delta.seconds) * 1000 + delta.microseconds // 1000


def affects(reason, signal):
    if reason == "Core event store unavailable":
        return signal == "turns"
    for service in ("core", "gateway"):
        if reason == service + " checkout unavailable":
            return False
        if reason.startswith((service + ": ", service + " ")):
            return signal == service
    return True


def turn_counts(report):
    if report.get("events") is None:
        return 0, 0, False
    events = obj(report["events"])
    counts = {}
    for row in array(events.get("rows")):
        row = obj(row)
        name = row.get("outcome")
        if not isinstance(name, str) or name in counts:
            raise ValueError("invalid or duplicate workflow outcome")
        counts[name] = integer(row.get("count"))
        if name.startswith("turn.") and name not in ("turn.completed", "turn.failed", "turn.interrupted", "turn.cancelled"):
            raise ValueError("unrecognized turn outcome")
    failed = counts.get("turn.failed", 0) + counts.get("turn.interrupted", 0)
    total = failed + counts.get("turn.completed", 0)
    if integer(events.get("attempted")) != total or integer(events.get("failed")) != failed:
        raise ValueError("workflow totals disagree with outcome rows")
    return failed, total, True


def service_counts(services, signal):
    if signal not in services:
        return 0, 0, False
    observed = complete = False
    failed = total = 0
    logs = array(obj(services[signal]).get("logs", []))
    if logs:
        complete = True
    for log in logs:
        log = obj(log)
        samples, attempts = integer(log.get("samples")), integer(log.get("total"))
        errors = sum(integer(log.get(k)) for k in ("clientErrors", "serverErrors", "transportErrors"))
        limited = integer(log.get("rateLimited", 0))
        if errors + limited > attempts or (attempts and not samples):
            raise ValueError("inconsistent request counters")
        if strings(log.get("gaps")):
            complete = False
        observed |= samples > 0
        failed += errors
        total += attempts
    return failed, total, observed and complete


def project(report, signal):
    if signal not in ("core", "gateway", "turns"):
        raise ValueError("unknown Miko signal")
    report = obj(report)
    services = obj(report.get("services"))
    gaps = strings(report.get("gaps"))
    failed, total, covered = turn_counts(report) if signal == "turns" else service_counts(services, signal)
    return {"signal": signal, "start_ms": millis(report.get("since")), "end_ms": millis(report.get("until")),
            "failures": failed, "attempts": total, "covered": covered and not any(affects(g, signal) for g in gaps)}
