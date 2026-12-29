"""Local, structured generation. Each sentence is checked before display."""
import json
import math
import os
from dataclasses import dataclass
from http.client import HTTPException
from itertools import product
from urllib import request

from .data import AS_OF
from .db import SQL, query
from .facts import facts


@dataclass(frozen=True)
class Summary:
    text: str
    source: str
    warning: str = ""


def provider():
    ollama = os.getenv("OLLAMA_MODEL", "").strip()
    container = os.path.exists("/.dockerenv")
    if ollama:
        host = "host.docker.internal" if container else "127.0.0.1"
        return ollama, f"http://{host}:11434/api/chat"
    host = "llm:8080" if container else "127.0.0.1:18081"
    return "Qwen2.5 0.5B", f"http://{host}/v1/chat/completions"


def _phrases(row):
    def count(value, noun):
        return f"{value} {noun}" + ("" if value == 1 else "s")

    return {
        "apr": [f"an APR of {row.apr:.2f}%", f"the {row.apr:.2f}% annual percentage rate"],
        "months_left": [f"{count(row.months_left, 'month')} remaining on the loan",
                        f"{count(row.months_left, 'month')} until maturity"],
        "tenure": [f"{count(row.tenure, 'month')} with the lender",
                   f"a customer relationship of {count(row.tenure, 'month')}"],
        "late": [count(row.late, "late payment")],
        "contacts": [count(row.contacts, "contact")],
        "complaints": [count(row.complaints, "complaint")],
    }


def _join(items, *, grouped_events=False):
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return (", plus " if grouped_events else " and ").join(items)
    return ", ".join(items[:-1]) + ", and " + items[-1]


def _direction(effect):
    return "higher" if effect > 0 else "lower" if effect < 0 else "neutral"


def choices(row, reasons):
    """Compose a sentence grammar from the current snapshot, preserving signed effects."""
    labels = facts(row)
    if len(reasons) != 3 or len({r["key"] for r in reasons}) != 3:
        raise ValueError("Missing or repeated driver")
    phrases = _phrases(row)
    groups = {}
    for item in reasons:
        key, effect = item["key"], item["impact"]
        if item["fact"] != labels[key] or not math.isfinite(effect):
            raise ValueError("Mismatch between saved driver and snapshot")
        groups.setdefault(_direction(effect), []).append(key)

    output = {}
    for direction, keys in groups.items():
        events = {"late", "contacts", "complaints"}
        recent = [phrases[k][0] for k in keys if k in events]
        group = [phrases[k] for k in keys if k not in events]
        if recent:
            group.append([f"{_join(recent)} in the last 90 days",
                          f"{_join(recent)} over the past 90 days"])
        if direction == "neutral":
            starts = ["The risk estimate is unchanged by "]
        else:
            starts = [f"The model links {direction} risk to ",
                      f"The model estimates {direction} risk with "]
            if output:
                starts = [f"It also links {direction} risk to ", f"It estimates {direction} risk with "]
        output[direction] = [
            start + _join(parts, grouped_events=len(recent) > 1) + "."
            for start in starts for parts in product(*group)
        ]
    return output


def validate(allowed, response):
    return (isinstance(response, dict) and response.keys() == allowed.keys()
            and all(isinstance(response[k], str) and response[k] in options
                    for k, options in allowed.items()))


class _LocalOnly(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise OSError("Model endpoint attempted a redirect")


def _generate(name, url, reasons, allowed):
    schema = {"type": "object", "additionalProperties": False, "required": list(allowed),
              "properties": {key: {"type": "string", "enum": variants}
                             for key, variants in allowed.items()}}
    messages = [
        {"role": "system", "content": "Write a concise manager summary of model behavior. "
         "Combine related facts by risk direction. Vary the phrasing. Preserve all numbers. "
         "Use only the supplied facts. Do not infer causes or propose actions."},
        {"role": "user", "content": json.dumps([
            {"fact": r["fact"], "direction": _direction(r["impact"])} for r in reasons])},
    ]
    ollama = url.endswith("/api/chat")
    body = {"messages": messages, "stream": False}
    if ollama:
        if "cloud" in name.lower():
            raise OSError("A local Ollama model is required")
        body.update(model=name, format=schema, options={"temperature": 0, "num_predict": 200})
    else:
        body.update(model="qwen-local", temperature=0, max_tokens=200,
                    response_format={"type": "json_schema", "json_schema": {
                        "name": "explanation", "strict": True, "schema": schema}})
    req = request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    # Never use system HTTP proxies for borrower data.
    with request.build_opener(request.ProxyHandler({}), _LocalOnly()).open(req, timeout=35) as stream:
        result = json.loads(stream.read(65536))
    message = result["message"] if ollama else result["choices"][0]["message"]
    return json.loads(message["content"])


def reword(row, reasons):
    try:
        allowed = choices(row, reasons)
    except (KeyError, TypeError, ValueError, AttributeError):
        return Summary("", "Unavailable", "The stored reasons do not match the borrower snapshot.")
    name, url = provider()
    try:
        response = _generate(name, url, reasons, allowed)
        if validate(allowed, response):
            return Summary(" ".join(response[k] for k in allowed), name)
        warning = "The model response did not pass the fact checks."
    except (OSError, HTTPException):
        warning = "The local model is unavailable or timed out."
    except (ValueError, KeyError, IndexError, TypeError):
        warning = "The local model returned an unreadable response."
    return Summary(" ".join(group[0] for group in allowed.values()), "Template", warning)


def verified_snapshot(db, customer_id, reasons):
    """Re-read consent, stored effects and the underlying pre-cutoff inputs."""
    features = (SQL / "features.sql").read_text().strip().rstrip(";")
    rows = query(db, f"""
        SELECT f.*, s.reasons FROM ({features}) f
        JOIN clean.scores s USING (customer_id)
        WHERE f.customer_id=%s AND f.consent AND s.cohort='Review'
    """, (AS_OF, int(customer_id)))
    if len(rows) != 1 or rows.iloc[0].reasons != reasons:
        return None
    return rows.iloc[0]
