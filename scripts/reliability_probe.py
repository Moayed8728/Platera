"""Measure the security limits and response times of a local PLATERA stack (Phase 6). Standard library only.

    python scripts/reliability_probe.py --origin http://127.0.0.1:18080 --out result.json

It creates accounts and orders and sends wrong passwords, so point it at a THROWAWAY stack with the dev profile and the
demo catalogue, never at one whose data matters. It refuses any address that is not this computer. One run takes about
a minute. Times depend on the computer: compare two runs on the same one, and do not read them as production figures.
"""
import argparse
import http.client
import json
import platform
import statistics
import sys
import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

PASSWORD = "probe only passphrase"
ADMIN = ("admin@example.invalid", "platera-demo-2026")
LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class Client:
    def __init__(self, origin):
        parts = urlsplit(origin)
        if parts.scheme != "http" or parts.hostname not in LOOPBACK:
            raise ValueError("Only a stack on this computer may be measured")
        self.host, self.port = parts.hostname, parts.port or 80

    def call(self, method, path, body=None, token=None, headers=None, raw=None):
        """Return (status, parsed body or None, milliseconds). Status 0 means the connection failed."""
        data = raw if raw is not None else None if body is None else json.dumps(body).encode()
        sent = {"Content-Type": "application/json"} if data is not None else {}
        if token:
            sent["Authorization"] = f"Bearer {token}"
        sent.update(headers or {})
        connection = http.client.HTTPConnection(self.host, self.port, timeout=30)
        started = time.perf_counter()
        try:
            connection.request(method, path, data, sent)
            answer = connection.getresponse()
            content = answer.read()
            elapsed = (time.perf_counter() - started) * 1000
            try:
                return answer.status, json.loads(content), elapsed
            except ValueError:
                return answer.status, None, elapsed
        except OSError:
            return 0, None, (time.perf_counter() - started) * 1000
        finally:
            connection.close()

    def customer(self):
        email = f"probe-{uuid.uuid4().hex}@example.test"
        credentials = {"email": email, "password": PASSWORD}
        status, _, _ = self.call("POST", "/api/v1/auth/register", credentials)
        status, session, _ = self.call("POST", "/api/v1/auth/login", credentials)
        if status != 200:
            raise RuntimeError(f"A probe account could not sign in: {status}")
        return email, session["accessToken"]


def summary(samples):
    """samples: [(status, body, ms)]"""
    times = sorted(sample[2] for sample in samples)
    return {"requests": len(samples), "statuses": {str(k): v for k, v in sorted(Counter(s[0] for s in samples).items())},
            "p50Ms": round(statistics.median(times), 1), "p95Ms": round(times[max(0, -(-len(times) * 95 // 100) - 1)], 1),
            "maxMs": round(times[-1], 1)}


def together(workers, jobs):
    with ThreadPoolExecutor(workers) as pool:
        return [future.result() for future in [pool.submit(job) for job in jobs]]


def latency(client, token, admin):
    store = client.call("GET", "/api/v1/stores")[1]
    store = (store["items"] if isinstance(store, dict) else store)[0]["id"]
    routes = {"stores": ("/api/v1/stores", None), "listings": ("/api/v1/listings", None),
              "storeListings": (f"/api/v1/stores/{store}/listings", None), "profile": ("/api/v1/users/me", token),
              "cart": ("/api/v1/cart", token), "orders": ("/api/v1/orders", token),
              "adminOverview": ("/api/v1/admin/overview", admin), "adminUsers": ("/api/v1/admin/users", admin),
              "adminAudit": ("/api/v1/admin/audit", admin), "adminListings": ("/api/v1/admin/listings", admin)}
    result = {}
    for name, (path, who) in routes.items():
        client.call("GET", path, token=who)
        result[name] = {"one": summary([client.call("GET", path, token=who) for _ in range(20)]),
                        "sixteen": summary(together(16, [lambda p=path, w=who: client.call("GET", p, token=w)] * 96))}
    return result


def sign_in_load(client):
    """Does a burst of sign-ins take the database connections that shoppers need?"""
    email, token = client.customer()
    quiet = summary(together(8, [lambda: client.call("GET", "/api/v1/users/me", token=token)] * 80))
    wrong = [{"email": f"nobody-{uuid.uuid4().hex}@example.test", "password": PASSWORD} for _ in range(400)]
    with ThreadPoolExecutor(64) as pool:
        burst = [pool.submit(client.call, "POST", "/api/v1/auth/login", body) for body in wrong]
        time.sleep(0.2)
        busy = summary(together(8, [lambda: client.call("GET", "/api/v1/users/me", token=token)] * 80))
        return {"profileQuiet": quiet, "profileDuringSignIns": busy, "signIns": summary([job.result() for job in burst])}


def guesses(client):
    """How many wrong passwords for one account are compared when they arrive together? The limit is 5."""
    email, _ = client.customer()
    body = {"email": email, "password": "wrong passphrase"}
    answers = together(64, [lambda: client.call("POST", "/api/v1/auth/login", body)] * 64)
    return summary(answers) | {"compared": sum(answer[0] == 401 for answer in answers)}


def large_bodies(client):
    """An unauthenticated caller sends far more than any valid request needs."""
    result = {}
    for megabytes in (1, 8, 19):
        raw = b'{"email":"' + b"a" * (megabytes * 1024 * 1024) + b'","password":"' + PASSWORD.encode() + b'"}'
        status, body, elapsed = client.call("POST", "/api/v1/auth/login", raw=raw)
        result[f"{megabytes}MB"] = {"status": status, "code": (body or {}).get("code"), "ms": round(elapsed, 1)}
    return result


def feedback_flood(client):
    """One recommendation, many feedback events with different keys, all within a minute."""
    _, token = client.customer()
    status, _, _ = client.call("PATCH", "/api/v1/cognitive-preferences", {"expectedVersion": 0, "enabled": True}, token)
    status, answer, _ = client.call("POST", "/api/v1/recommendations", {
        "text": "I have RM20 and want dinner for two", "contractVersion": 2}, token)
    offered = [item for item in (answer or {}).get("results", []) if item.get("recommendationId")]
    if not offered:
        return {"notMeasured": f"no quoted recommendation: {status} {(answer or {}).get('outcome')}"}
    path = f"/api/v1/recommendations/{offered[0]['recommendationId']}/feedback"
    body = {"recommendationVersion": offered[0]["recommendationVersion"], "event": "ACCEPT"}
    return summary([client.call("POST", path, body, token, {"Idempotency-Key": str(uuid.uuid4())}) for _ in range(90)])


def password_changes(client):
    """One customer sends many password changes at once. Does everybody else still get an answer?"""
    _, other = client.customer()
    _, token = client.customer()
    same = {"currentPassword": PASSWORD, "newPassword": PASSWORD}
    with ThreadPoolExecutor(48) as pool:
        burst = [pool.submit(client.call, "POST", "/api/v1/users/me/password", same, token) for _ in range(144)]
        time.sleep(0.3)
        others = summary(together(8, [lambda: client.call("GET", "/api/v1/users/me", token=other)] * 40))
        return {"others": others, "changes": summary([job.result() for job in burst])}


def order_history(client):
    """A customer with a full page of orders."""
    _, token = client.customer()
    listings = client.call("GET", "/api/v1/listings")[1]["items"]
    placed = 0
    for listing in sorted(listings, key=lambda row: -row["availablePackages"])[:40]:
        slots = [s for s in client.call("GET", f"/api/v1/stores/{listing['storeId']}/pickup-slots")[1]["items"]
                 if s["endsAt"] < listing["expiresAt"] and s["remaining"] > 0]
        if not slots:
            continue
        status, cart, _ = client.call("PUT", "/api/v1/cart", {"items": [{"listingId": listing["id"], "packages": 1}]}, token)
        intent = client.call("POST", "/api/v1/checkout/intents", token=token)[1] if status == 200 else None
        placed += bool(intent) and client.call("POST", "/api/v1/checkout", {
            "intentId": intent["id"], "pickupSlotId": slots[0]["id"], "expectedTotal": cart["total"]},
            token, {"Idempotency-Key": str(uuid.uuid4())})[0] == 201
        if placed == 20:
            break
    return {"orders": placed, "one": summary([client.call("GET", "/api/v1/orders", token=token) for _ in range(20)]),
            "sixteen": summary(together(16, [lambda: client.call("GET", "/api/v1/orders", token=token)] * 96))}


def registrations(client):
    return summary(together(8, [lambda: client.call("POST", "/api/v1/auth/register", {
        "email": f"probe-{uuid.uuid4().hex}@example.test", "password": PASSWORD})] * 60))


def checkouts(client):
    """Customers race for the same packages. More orders than packages would mean overselling."""
    listings = client.call("GET", "/api/v1/listings")[1]
    listings = listings["items"] if isinstance(listings, dict) else listings
    for listing in sorted(listings, key=lambda row: row["availablePackages"]):
        slots = client.call("GET", f"/api/v1/stores/{listing['storeId']}/pickup-slots")[1]
        slots = [s for s in (slots["items"] if isinstance(slots, dict) else slots or [])
                 if s["endsAt"] < listing["expiresAt"] and s.get("remaining", 0) > 0]
        if slots:
            break
    else:
        return {"notMeasured": "no listing with an open pickup time"}
    stock, seats = listing["availablePackages"], slots[0]["remaining"]
    share = max(1, stock // 4)

    def buy():
        _, token = client.customer()
        status, cart, _ = client.call("PUT", "/api/v1/cart", {"items": [{"listingId": listing["id"], "packages": share}]}, token)
        if status != 200:
            return status, None, 0.0
        status, intent, _ = client.call("POST", "/api/v1/checkout/intents", token=token)
        if status != 201:
            return status, None, 0.0
        return client.call("POST", "/api/v1/checkout", {"intentId": intent["id"], "pickupSlotId": slots[0]["id"],
                           "expectedTotal": cart["total"]}, token, {"Idempotency-Key": str(uuid.uuid4())})

    answers = together(12, [buy] * 12)
    placed = sum(answer[0] == 201 for answer in answers)
    return summary(answers) | {"packages": stock, "perOrder": share, "pickupPlaces": seats, "placed": placed,
                               "oversold": placed * share > stock or placed > seats}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--origin", required=True)
    parser.add_argument("--label", default="")
    parser.add_argument("--out", type=argparse.FileType("x", encoding="utf-8"))
    args = parser.parse_args(argv)
    client = Client(args.origin)
    started = time.perf_counter()
    _, token = client.customer()
    status, session, _ = client.call("POST", "/api/v1/auth/login", dict(zip(("email", "password"), ADMIN)))
    if status != 200:
        parser.error("The demo administrator cannot sign in; this is not a dev stack")
    report = {"label": args.label, "environment": {"system": platform.system(), "machine": platform.machine(),
              "note": "one computer runs the client, Java, Python and PostgreSQL"},
              "latency": latency(client, token, session["accessToken"])}
    for name, probe in (("checkouts", checkouts), ("feedback", feedback_flood), ("largeBodies", large_bodies),
                        ("registrations", registrations), ("parallelGuesses", guesses), ("signInLoad", sign_in_load),
                        ("passwordChanges", password_changes), ("orderHistory", order_history)):
        report[name] = probe(client)
    report["seconds"] = round(time.perf_counter() - started, 1)
    text = json.dumps(report, indent=1) + "\n"
    if args.out:
        args.out.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
