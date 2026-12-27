"""Scripted customer journeys against the real Java, Python and PostgreSQL services (Phase 5, issue #42).

Synthetic, developer-written scenarios: not a user study and not a protected test. Expected results come from
docs/evaluation/scenarios.json, from hand calculations written next to each case, or from `cheapest`, a table that
shares no code with the search. Use a throwaway stack only: every case switches off all other listings.

    COMPOSE_PROJECT_NAME=platera-p5-eval BACKEND_PORT=18473 docker compose up -d --build
    uv --directory ai-service run --locked python ../scripts/customer_journeys.py --project platera-p5-eval \
        --base http://localhost:18473 --out ../docs/evaluation/customer-journeys

`--only quote-expiry` waits for a real quote to expire (about ten minutes) and is a separate run.
"""
import argparse
import csv
import json
import math
import platform
import random
import subprocess
import sys
import time
import traceback
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
FORMAT = "platera-customer-journeys-v1"
SEED = 20270108
CHICKEN, BROCCOLI, CAULIFLOWER = (f"30000000-0000-4000-8000-{n:012d}" for n in (1, 2, 3))
SKILLET = "60000000-0000-4000-8000-000000000001"
GRAMS_FOR_TWO = {CHICKEN: 300, BROCCOLI: 200}  # the seeded recipe
OWNERS = ("AI_MODEL", "MARKETPLACE", "MERCHANT_METADATA", "INFRASTRUCTURE")
METHODS = ("exhaustive", "greedy", "astar", "branch_and_bound")
PASSWORD = "synthetic-only-2026"


# --- independent expectations -------------------------------------------------------------------------------------

def cents(value):
    return int(Decimal(str(value)) * 100)


def money(value):
    return None if value is None else f"{value // 100}.{value % 100:02d}"


def needs_for(servings, days=1):
    return {ingredient: grams * servings * days // 2 for ingredient, grams in GRAMS_FOR_TWO.items()}


def purchasable(offer, now):
    return offer["active"] and offer["stock"] > 0 and offer["expires"] > now


def cheapest(offers, needs, now):
    """Lowest cost in cents of whole packages from one store, or None. A bounded knapsack table, not a search."""
    best = None
    for store in {offer["store"] for offer in offers}:
        total = 0
        for ingredient, needed in needs.items():
            table = [0] + [None] * needed
            for offer in offers:
                if offer["store"] != store or offer["ingredient"] != ingredient or not purchasable(offer, now):
                    continue
                for _ in range(offer["stock"]):
                    for amount in range(needed, 0, -1):
                        before = table[max(0, amount - offer["grams"])]
                        if before is not None and (table[amount] is None or before + cents(offer["price"]) < table[amount]):
                            table[amount] = before + cents(offer["price"])
            if table[needed] is None:
                total = None
                break
            total += table[needed]
        if total is not None and (best is None or total < best):
            best = total
    return best


def basket_problems(offers, needs, budget, store, items, total, now):
    """Everything wrong with a basket, judged only from the fixture that was put in the database."""
    known = {offer["id"]: offer for offer in offers}
    problems = []
    if len({item["listingId"] for item in items}) != len(items) or not items:
        problems.append("DUPLICATE_OR_EMPTY")
    if any(item["listingId"] not in known for item in items):
        return problems + ["UNKNOWN_LISTING"]
    lines = [(known[item["listingId"]], item["packages"]) for item in items]
    if any(offer["store"] != store for offer, _ in lines):
        problems.append("OTHER_STORE")
    if any(not purchasable(offer, now) for offer, _ in lines):
        problems.append("NOT_PURCHASABLE")
    if any(type(count) is not int or not 1 <= count <= offer["stock"] for offer, count in lines):
        problems.append("STOCK")
    for ingredient, needed in needs.items():
        if sum(offer["grams"] * count for offer, count in lines if offer["ingredient"] == ingredient) < needed:
            problems.append("NOT_ENOUGH_INGREDIENT")
    if any(offer["ingredient"] not in needs for offer, _ in lines):
        problems.append("UNNEEDED_PRODUCT")
    if sum(cents(offer["price"]) * count for offer, count in lines) != cents(total):
        problems.append("WRONG_TOTAL")
    if cents(total) > cents(budget):
        problems.append("OVER_BUDGET")
    return problems


# --- services -----------------------------------------------------------------------------------------------------

class Infrastructure(Exception):
    """The stack did not answer, so the case says nothing about the product."""


def iso(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def now():
    return datetime.now(timezone.utc)


class Stack:
    def __init__(self, base, project):
        self.base, self.project, self.calls, self.merchant = base.rstrip("/"), project, [], None

    def request(self, method, path, body=None, token=None, headers=None, raw=None, content="application/json"):
        data = raw if raw is not None else None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data=data, method=method, headers={
            **({"Content-Type": content} if data is not None else {}),
            **({"Authorization": f"Bearer {token}"} if token else {}), **(headers or {})})
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                status, text = response.status, response.read()
        except urllib.error.HTTPError as error:
            status, text = error.code, error.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            raise Infrastructure(type(error).__name__) from None
        elapsed = (time.perf_counter() - start) * 1000
        try:
            value = json.loads(text) if text else {}
        except ValueError:
            value = {}
        return status, value, elapsed

    def sql(self, statement):
        done = subprocess.run(["docker", "exec", "-i", f"{self.project}-database-1", "sh", "-c",
                               "psql -v ON_ERROR_STOP=1 -qtA -U $POSTGRES_USER -d $POSTGRES_DB"],
                              input=statement, capture_output=True, text=True, timeout=30)
        if done.returncode:
            raise Infrastructure("SQL: " + done.stderr.strip()[:200])
        return done.stdout.strip()

    def service(self, action, name):
        subprocess.run(["docker", action, f"{self.project}-{name}-1"], capture_output=True, check=True, timeout=60)

    def sign_in(self, email, password=PASSWORD):
        status, value, _ = self.request("POST", "/api/v1/auth/login", {"email": email, "password": password})
        if status != 200:
            raise Infrastructure(f"sign-in {status}")
        return value["accessToken"]

    def owner(self):
        # The documented development seed account; its token lasts 15 minutes.
        if not self.merchant or time.monotonic() - self.merchant[1] > 600:
            self.merchant = self.sign_in("merchant@example.invalid", "platera-demo-2026"), time.monotonic()
        return self.merchant[0]


class Customer:
    def __init__(self, case):
        self.case, self.stack = case, case.stack
        email = f"journey-{uuid4().hex[:12]}@example.invalid"
        status, _, _ = self.stack.request("POST", "/api/v1/auth/register",
                                          {"email": email, "password": PASSWORD, "displayName": "Synthetic shopper"})
        if status != 201:
            raise Infrastructure(f"sign-up {status}")
        self.token = self.stack.sign_in(email)

    def call(self, kind, method, path, body=None, **options):
        status, value, elapsed = self.stack.request(method, "/api/v1" + path, body, self.token, **options)
        self.case.calls.append({"kind": kind, "status": status, "ms": round(elapsed, 1)})
        return status, value

    def ask(self, text, pantry=None):
        body = {"contractVersion": 2, "text": text}
        if pantry:
            body["confirmedInputs"] = {"pantry": pantry}
        return self.call("recommend", "POST", "/recommendations", body)

    def cart(self):
        return self.call("cart-read", "GET", "/cart")[1]

    def put_items(self, *items):
        return self.call("cart-items", "PUT", "/cart", {"items": [{"listingId": i, "packages": n} for i, n in items]})

    def take_quote(self, quote, revision=None, **changes):
        return self.call("quote-import", "PUT", "/cart", {
            "recommendationQuoteId": quote, "expectedCartRevision": revision or self.cart()["revision"],
            "confirmed": True, **changes})

    def intent(self):
        return self.call("checkout-intent", "POST", "/checkout/intents")

    def checkout(self, intent, slot, total, key=None):
        return self.call("checkout", "POST", "/checkout", {"intentId": intent, "pickupSlotId": slot, "expectedTotal": total},
                         headers={"Idempotency-Key": key or str(uuid4())})

    def buy(self, world, total):
        status, intent = self.intent()
        return self.checkout(intent["id"], world.slot, total) if status in (200, 201) else (status, intent)

    def pantry_add(self, ingredient, grams, days=9, source="MANUAL"):
        _, capability = self.call("pantry-capability", "POST", "/pantry/create-capabilities")
        date = iso(now() + timedelta(days=days))
        return self.call("pantry-add", "POST", "/pantry", {
            "createCapabilityId": capability["id"], "ingredientId": ingredient, "quantity": str(grams), "unit": "G",
            "expiresAt": date, "storageUntil": date, "source": source, "confirmed": True},
            headers={"Idempotency-Key": str(uuid4())})

    def snapshot(self):
        status, value = self.call("plan-snapshot", "POST", "/meal-plan-snapshots")
        if status != 201:
            raise Infrastructure(f"plan snapshot {status}")
        return value

    def plan(self, days, servings, budget, pantry=(), allergies=()):
        snapshot = self.snapshot()
        return self.call("plan", "POST", "/meal-plans", {
            "snapshotId": snapshot["snapshotId"], "days": days, "servings": servings, "budget": budget,
            "allergyStatement": "REPORTED" if allergies else "USER_STATED_NONE", "allergies": list(allergies),
            "dietaryRestrictions": [], "acceptedStorageNoticeVersion": snapshot["storageNoticeVersion"],
            "pantry": [{"entryId": entry["id"], "version": entry["version"]} for entry in pantry]})

    def reconsider(self, plan, change=None, kind="repair", version=None):
        body = {"expectedVersion": plan["version"] if version is None else version,
                "snapshotId": self.snapshot()["snapshotId"]}
        if change:
            kind, body["change"] = "alternatives", change
        return self.call(f"plan-{kind}", "POST", f"/meal-plans/{plan['planId']}/{kind}", body)

    def confirm(self, result, confirmed=True, key=None):
        return self.call("plan-confirm", "POST", f"/meal-plans/{result['plan']['planId']}/confirm", {
            "expectedVersion": result["plan"]["version"], "snapshotId": result["snapshotId"],
            "draftId": result["drafts"][0]["draftId"], "userConfirmed": confirmed},
            headers={"Idempotency-Key": key or str(uuid4())})

    def saved(self, plan):
        return self.call("plan-read", "GET", f"/meal-plans/{plan['planId']}")


# --- controlled catalog -------------------------------------------------------------------------------------------

def offer(name, ingredient, grams, price, stock=6, store=0, days=10, active=True):
    return {"name": name, "ingredient": ingredient, "grams": grams, "price": price, "stock": stock, "store": store,
            "days": days, "active": active}


class World:
    """One or more fresh stores holding exactly the given offers; every other listing is switched off."""

    def __init__(self, stack, offers, evidence=False, capacity=20, stores=None):
        self.stack = stack
        self.stores = [str(uuid4()) for _ in range(stores or max(row["store"] for row in offers) + 1)]
        self.slots = [str(uuid4()) for _ in self.stores]
        self.offers = [{**row, "id": str(uuid4()), "product": str(uuid4()), "store": self.stores[row["store"]],
                        "expires": now() + timedelta(days=row["days"])} for row in offers]
        starts, ends = iso(now() + timedelta(hours=1)), iso(now() + timedelta(hours=3))
        lines = ["BEGIN;", "UPDATE listing SET active = false WHERE active;"]
        for store, slot in zip(self.stores, self.slots):
            lines.append(f"INSERT INTO store (id, merchant_id, name, city) VALUES ('{store}', "
                         f"'10000000-0000-4000-8000-000000000001', 'Synthetic journey store', 'Johor Bahru');")
            lines.append(f"INSERT INTO pickup_slot (id, store_id, starts_at, ends_at, capacity) VALUES "
                         f"('{slot}', '{store}', '{starts}', '{ends}', {capacity});")
        for row in self.offers:
            ingredient = f"'{row['ingredient']}'" if row["ingredient"] else "NULL"
            lines.append(f"INSERT INTO product (id, ingredient_id, name, package_quantity, package_unit) VALUES "
                         f"('{row['product']}', {ingredient}, '{row['name']}', {row['grams']}, 'G');")
            lines.append(f"INSERT INTO listing (id, store_id, product_id, original_price, discounted_price, expires_at, active)"
                         f" VALUES ('{row['id']}', '{row['store']}', '{row['product']}', 999.00, {row['price']}, "
                         f"'{iso(row['expires'])}', {str(row['active']).lower()});")
            lines.append(f"INSERT INTO inventory (listing_id, on_hand, reserved) VALUES ('{row['id']}', {row['stock']}, 0);")
        stack.sql("\n".join(lines + ["COMMIT;"]))
        for row in self.offers if evidence else ():
            self.label_date(row["name"])

    @property
    def slot(self):
        return self.slots[0]

    def __getitem__(self, name):
        return next(row for row in self.offers if row["name"] == name)

    def label_date(self, name):
        row = self[name]
        self._merchant("PUT", f"/listings/{row['id']}/storage-evidence", row,
                       {"storageUntil": iso(row["expires"] - timedelta(hours=1)), "confirmed": True})

    def change(self, name, **values):
        """A change made by the store through the real Merchant API."""
        row = self[name]
        wire = {"price": "discountedPrice", "stock": "onHand", "active": "active", "expires": "expiresAt"}
        self._merchant("PATCH", f"/listings/{row['id']}", row,
                       {wire[key]: iso(value) if key == "expires" else value for key, value in values.items()})
        row.update(values)

    def expire(self, name):
        """The clock cannot be moved, so the date is moved in the database instead."""
        self[name]["expires"] = now() - timedelta(minutes=1)
        self.stack.sql(f"UPDATE listing SET expires_at = '{iso(self[name]['expires'])}' WHERE id = '{self[name]['id']}';")

    def fill_slot(self):
        self.stack.sql(f"UPDATE pickup_slot SET reserved = capacity WHERE id = '{self.slot}';")

    def inventory(self, name):
        return self.stack.sql(f"SELECT on_hand || '/' || reserved FROM inventory WHERE listing_id = '{self[name]['id']}';")

    def _merchant(self, method, path, row, body):
        status, value, _ = self.stack.request(method, f"/api/v1/merchant/stores/{row['store']}{path}", body, self.stack.owner())
        if status != 200:
            raise Infrastructure(f"Merchant change {status} {value.get('code')}")


def skillet_shop(**changes):
    """The scenarios.json catalog: one pair costs RM13.50."""
    return [offer("chicken", CHICKEN, 400, "9.00", **changes), offer("broccoli", BROCCOLI, 250, "4.50")]


def merchant_fixture(name):
    """The Merchant module's own committed change scenarios, with dates moved to today."""
    path = ROOT / "backend/src/test/resources/merchant/scenarios/merchant-scenarios.v1.json"
    scenario = next(row for row in json.loads(path.read_text(encoding="utf-8"))["scenarios"] if row["name"] == name)
    return [offer(row["name"], row["ingredientId"], int(Decimal(row["packageQuantity"])), row["discountedPrice"],
                  row["availablePackages"]) for row in scenario["snapshotListings"] if row["packageUnit"] == "G"]


SMALL, LARGE, FLORETS, CAULI = ("Chicken breast, 500 g", "Chicken breast, 1 kg", "Broccoli florets, 250 g", "Cauliflower, 400 g")


# --- cases --------------------------------------------------------------------------------------------------------

CASES = []


def case(name, group, feasible, given, expected):
    def register(function):
        CASES.append({"id": name, "group": group, "feasible": feasible, "input": given, "expected": expected, "run": function})
        return function
    return register


class Case:
    def __init__(self, stack, spec):
        self.stack, self.spec, self.calls, self.checks, self.notes = stack, spec, [], [], {}
        self.basket, self.limitation, self.replies = None, None, None  # replies: shown again to the real app screens

    def check(self, owner, name, expected, actual):
        assert owner in OWNERS
        self.checks.append({"owner": owner, "check": name, "expected": expected, "actual": actual, "pass": expected == actual})
        return expected == actual

    def refused(self, name, reply, *expected, owner="MARKETPLACE"):
        status, value = reply
        return self.check(owner, name, list(expected), [status, value.get("code")])

    def customer(self):
        return Customer(self)

    def judge(self, world, needs, budget, store, items, total):
        problems = basket_problems(world.offers, needs, budget, store, items, total, now())
        self.basket = "VALID" if not problems and self.basket != "INVALID" else "INVALID"
        return self.check("AI_MODEL", "basket satisfies the fixture", [], problems)

    def order(self, customer, world, quote, total):
        """Import a confirmed quote and buy it. Returns the order, or None after recording what failed."""
        status, cart = customer.take_quote(quote["id"])
        lines = lambda rows: sorted([row["listingId"], row["packages"]] for row in rows)  # noqa: E731
        if not self.check("MARKETPLACE", "quote imported", [200, total, lines(quote["items"])],
                          [status, cart.get("total"), lines(cart.get("items", []))]):
            return None
        status, order = customer.buy(world, total)
        if not self.check("MARKETPLACE", "order placed", [201, "PLACED", total, lines(quote["items"])],
                          [status, order.get("status"), order.get("total"), lines(order.get("items", []))]):
            return None
        return order

    def result(self):
        passed = bool(self.checks) and all(row["pass"] for row in self.checks)
        failed = [row for row in self.checks if not row["pass"]]
        spec = self.spec
        return {"scenario": spec["id"], "group": spec["group"], "feasible": spec["feasible"], "input": spec["input"],
                "expected": spec["expected"],
                "outcome": "FAILED" if not passed else "COMPLETED" if spec["feasible"] else "CORRECT_REJECTION",
                "failureCategory": failed[0]["owner"] if failed else None, "limitation": self.limitation,
                "basketValidity": self.basket or "NO_BASKET",
                "customerMs": round(sum(row["ms"] for row in self.calls), 1),
                "checks": self.checks, "calls": self.calls, "record": self.notes, "replies": self.replies}


def shared_case(spec, variants, listings, as_written):
    """One case of docs/evaluation/scenarios.json through the real API, bought when it is feasible.

    `as_written` sends the case's own sentence and judges only the reply. Otherwise the same budget, people and
    ingredients are sent in a wording that Java accepts, so that baskets are measured apart from language.
    """
    variant = variants[spec["fixture"]]
    text = spec["text"] if as_written else supported(spec["fields"])

    def run(c):
        rows = []
        for key in variant.get("listingIds", ("chicken", "broccoli")):
            rows.append(offer(key, {"chicken": CHICKEN, "broccoli": BROCCOLI, "cauliflower": CAULIFLOWER}[key],
                              variant.get("packageOverridesG", {}).get(key, listings[key]["packageG"]),
                              variant.get("discountOverrides", {}).get(key, listings[key]["price"]),
                              variant.get("stockOverrides", {}).get(key, listings[key]["stock"]),
                              days=-1 if key in variant.get("expiresOverrides", {}) else 10))
        world, customer = World(c.stack, rows), c.customer()
        if variant.get("simulateHttpFailure"):
            c.stack.service("stop", "ai-service")
            try:
                c.refused("clear service message", customer.ask(text), 503, "COGNITIVE_UNAVAILABLE", owner="AI_MODEL")
                c.check("MARKETPLACE", "ordinary cart still works", 200, customer.put_items((world["chicken"]["id"], 1))[0])
            finally:
                c.stack.service("start", "ai-service")
                wait_ready(c.stack)
            return
        status, reply = customer.ask(text)
        c.check("AI_MODEL", "outcome", [200, spec["expectedOutcome"]], [status, reply.get("outcome")])
        found = reply.get("results") or []
        wanted = spec["expectedBasket"]
        names = {row["id"]: row["name"] for row in world.offers}
        actual = {"packages": {names.get(i["listingId"], "?"): i["packages"] for i in found[0]["items"]},
                  "total": found[0]["total"]} if found else None
        c.notes["basket"] = actual
        c.check("AI_MODEL", "basket", wanted, actual)
        if found and wanted and not as_written:
            needs = needs_for(spec["fields"]["servings"])
            c.judge(world, needs, spec["fields"]["budget"], found[0]["storeId"], found[0]["items"], found[0]["total"])
            order = c.order(customer, world, found[0]["cartQuote"], found[0]["total"])
            if order:
                c.check("MARKETPLACE", "order history", [order["id"]],
                        [row["id"] for row in customer.call("orders", "GET", "/orders")[1]["items"]])
    return run


def supported(fields):
    return f"I have RM{fields['budget'].removesuffix('.00')} and want dinner for {fields['servings']} using chicken breast and broccoli."


REWORDED = ("E02", "E03", "E06", "E07")  # E01, E04, E05 and E08 test the sentence itself


def register_shared():
    data = json.loads((ROOT / "docs/evaluation/scenarios.json").read_text(encoding="utf-8"))
    for as_written in (True, False):
        for spec in data["cases"]:
            if spec["id"] == "E07" if as_written else not (spec["id"].startswith("B") or spec["id"] in REWORDED):
                continue
            spec = {"fields": {"budget": "20.00", "servings": 2}, **spec}
            CASES.append({"id": ("T-" if as_written else "") + spec["id"], "group": "language" if as_written else "basket",
                          "feasible": spec["expectedOutcome"] == "RECOMMENDED",
                          "input": f"{spec['text'] if as_written else supported(spec['fields'])} [{spec['fixture']}]",
                          "expected": f"{spec['expectedOutcome']} {json.dumps(spec['expectedBasket'])}",
                          "run": shared_case(spec, data["catalog"]["variants"], data["catalog"]["listings"], as_written)})


def random_shops(count=40):
    rng = random.Random(SEED)
    for number in range(1, count + 1):
        rows = [offer(f"{label} {store}{k}", ingredient, rng.choice((100, 150, 200, 250, 400, 500)),
                      f"{rng.randint(1, 12)}.{rng.randrange(0, 100, 10):02d}", rng.randint(1, 5), store)
                for store in range(3) for label, ingredient in (("chicken", CHICKEN), ("broccoli", BROCCOLI))
                for k in range(rng.randint(0, 3))]
        yield f"R{number:02d}", rows, rng.randint(1, 6), rng.randint(8, 60)


def solve(world, servings, budget):
    """The same case for every search method, straight from the engine."""
    from app.knowledge import Constraints, KnowledgeGraph
    from app.search import search_basket
    from app.snapshot import Snapshot
    from uuid import UUID
    graph = KnowledgeGraph(Snapshot.model_validate({
        "referenceTime": iso(now()), "text": "Synthetic comparison", "substitutions": [],
        "recipes": [{"id": SKILLET, "name": "Skillet", "baseServings": 2, "preparationMinutes": 25, "provenance": "Synthetic",
                     "ingredients": [{"ingredientId": i, "quantity": f"{g}.000", "unit": "G"} for i, g in GRAMS_FOR_TWO.items()]}],
        "listings": [{"id": row["id"], "storeId": row["store"], "productId": row["product"], "ingredientId": row["ingredient"],
                      "name": row["name"], "packageQuantity": f"{row['grams']}.000", "packageUnit": "G",
                      "discountedPrice": row["price"], "availablePackages": row["stock"], "expiresAt": iso(row["expires"])}
                     for row in world.offers],
        "ingredients": [{"id": i, "name": n, "aliases": []} for i, n in ((CHICKEN, "chicken breast"), (BROCCOLI, "broccoli"))]}))
    derived = graph.derive(UUID(SKILLET), servings)
    for method in METHODS:
        yield method, search_basket(graph, derived, budget * 100, Constraints(), method=method)


def random_case(rows, servings, budget):
    def run(c):
        world, needs = World(c.stack, rows, stores=3), needs_for(servings)
        optimum = cheapest(world.offers, needs, now())
        feasible = optimum is not None and optimum <= budget * 100
        c.spec["feasible"], c.spec["expected"] = feasible, f"cheapest basket RM{money(optimum)}" if feasible else "no basket"
        c.notes.update(optimumCents=optimum, budgetCents=budget * 100, search=[])
        buyer = c.customer()
        for method, found in solve(world, servings, budget):
            row = {"method": method, "outcome": found.outcome, "costCents": found.cost_cents, "states": found.expanded_states,
                   "ms": round(found.elapsed_seconds * 1000, 3), "complete": found.complete, "problems": None, "cart": None}
            if found.outcome == "FOUND":
                items = [{"listingId": str(listing), "packages": count} for listing, count in found.lines]
                row.update(store=str(found.store), items=items, problems=basket_problems(
                    world.offers, needs, budget, str(found.store), items, money(found.cost_cents), now()))
                status, cart = buyer.put_items(*((item["listingId"], item["packages"]) for item in items))
                row["cart"] = "ACCEPTED" if [status, cart.get("total")] == [200, money(found.cost_cents)] else "REFUSED"
            c.notes["search"].append(row)
        c.calls.clear()  # the comparison is not part of the customer's journey
        customer = c.customer()
        status, reply = customer.ask(f"I have RM{budget} and want dinner for {servings}.")
        c.check("AI_MODEL", "outcome", [200, "RECOMMENDED" if feasible else "NO_FEASIBLE_RECIPE"], [status, reply.get("outcome")])
        found = reply.get("results") or []
        for item in found:
            c.judge(world, needs, budget, item["storeId"], item["items"], item["total"])
        if feasible and found:
            c.check("AI_MODEL", "first match is the cheapest", money(optimum), found[0]["total"])
            world.slots.insert(0, world.slots[world.stores.index(found[0]["storeId"])])
            c.order(customer, world, found[0]["cartQuote"], found[0]["total"])
    return run


def register_random():
    for name, rows, servings, budget in random_shops():
        CASES.append({"id": name, "group": "basket-random", "feasible": None, "expected": None,
                      "input": f"RM{budget} for {servings}; seed {SEED}, {len(rows)} offers in 3 stores",
                      "run": random_case(rows, servings, budget)})


ASK = "I have RM20 and want dinner for two."


def quoted(c, rows=None, ask=ASK, **options):
    world, customer = World(c.stack, rows or skillet_shop(), **options), c.customer()
    status, reply = customer.ask(ask)
    if not c.check("AI_MODEL", "a match is offered first", [200, "RECOMMENDED"], [status, reply.get("outcome")]):
        raise Infrastructure("setup produced no quote")
    return world, customer, reply["results"][0]


def rejected_import(name, given, expected, change, code, status=409):
    @case(name, "journey", False, given, expected)
    def run(c):
        world, customer, match = quoted(c)
        before = customer.put_items((world["chicken"]["id"], 1))[1]
        change(world)
        c.refused("import refused", customer.take_quote(match["cartQuote"]["id"]), status, code)
        after = customer.cart()
        c.check("MARKETPLACE", "existing cart untouched", [before["items"], before["revision"]], [after["items"], after["revision"]])


rejected_import("J01", "Listing switched off after the match", "Refused; cart kept",
                lambda w: w.change("broccoli", active=False), "LISTING_UNAVAILABLE")
rejected_import("J02", "Price raised RM4.50 to RM5.25 after the match", "Refused; cart kept",
                lambda w: w.change("broccoli", price="5.25"), "PRICE_CHANGED")
rejected_import("J03", "Price lowered RM4.50 to RM4.00 after the match", "Refused; customer sees a fresh price first",
                lambda w: w.change("broccoli", price="4.00"), "PRICE_CHANGED")
rejected_import("J04", "Stock recounted to 0 after the match", "Refused; cart kept",
                lambda w: w.change("broccoli", stock=0), "LISTING_UNAVAILABLE")
rejected_import("J05", "Listing expired after the match", "Refused; cart kept", lambda w: w.expire("broccoli"), "LISTING_UNAVAILABLE")
rejected_import("J06", "Every pickup place taken after the match", "Refused; cart kept", lambda w: w.fill_slot(), "PICKUP_UNAVAILABLE")


@case("J07", "journey", True, "Price raised after the match, then the customer asks again", "New price shown and bought")
def j07(c):
    world, customer, match = quoted(c)
    world.change("broccoli", price="5.25")
    c.refused("old quote refused", customer.take_quote(match["cartQuote"]["id"]), 409, "PRICE_CHANGED")
    fresh = customer.ask(ASK)[1]["results"][0]
    c.check("AI_MODEL", "fresh total", "14.25", fresh["total"])
    c.judge(world, needs_for(2), 20, fresh["storeId"], fresh["items"], fresh["total"])
    c.order(customer, world, fresh["cartQuote"], "14.25")


@case("J08", "journey", False, "Quote of another customer, and an unknown quote", "Both not found; carts empty")
def j08(c):
    _, _, match = quoted(c)
    other = c.customer()
    c.refused("other customer's quote", other.take_quote(match["cartQuote"]["id"]), 404, "CART_QUOTE_NOT_FOUND")
    c.refused("unknown quote", other.take_quote(str(uuid4())), 404, "CART_QUOTE_NOT_FOUND")
    c.check("MARKETPLACE", "cart stays empty", [], other.cart()["items"])


@case("J09", "journey", False, "Import with confirmed=false, without confirmation, and with a client price", "All invalid; cart empty")
def j09(c):
    _, customer, match = quoted(c)
    quote = match["cartQuote"]["id"]
    c.refused("confirmed false", customer.take_quote(quote, confirmed=False), 400, "VALIDATION_FAILED")
    c.refused("confirmation missing", customer.take_quote(quote, confirmed=None), 400, "VALIDATION_FAILED")
    c.refused("client price added", customer.take_quote(quote, total="0.01"), 400, "VALIDATION_FAILED")
    c.check("MARKETPLACE", "cart stays empty", [], customer.cart()["items"])


@case("J10", "journey", False, "Cart changed on another device before confirming", "Refused; the newer cart is kept")
def j10(c):
    world, customer, match = quoted(c)
    old = customer.cart()["revision"]
    newer = customer.put_items((world["chicken"]["id"], 2))[1]
    c.refused("stale revision", customer.take_quote(match["cartQuote"]["id"], old), 409, "CART_CHANGED")
    c.check("MARKETPLACE", "newer cart kept", newer, customer.cart())


@case("J11", "journey", True, "Existing cart replaced after confirmation with the current revision", "Basket replaces the cart and is bought")
def j11(c):
    world, customer, match = quoted(c)
    customer.put_items((world["chicken"]["id"], 3))
    c.order(customer, world, match["cartQuote"], "13.50")


@case("J12", "journey", False, "Baskets that cannot exist: two stores, duplicate line, zero, too many, unknown", "Each refused; cart empty")
def j12(c):
    world = World(c.stack, skillet_shop() + [offer("elsewhere", BROCCOLI, 250, "4.00", store=1)])
    customer = c.customer()
    chicken = world["chicken"]["id"]
    c.refused("two stores", customer.put_items((chicken, 1), (world["elsewhere"]["id"], 1)), 409, "STORE_MISMATCH")
    c.refused("duplicate line", customer.put_items((chicken, 1), (chicken, 1)), 400, "DUPLICATE_LISTING")
    c.refused("zero packages", customer.put_items((chicken, 0)), 400, "VALIDATION_FAILED")
    c.refused("more than the stock", customer.put_items((chicken, 7)), 409, "LISTING_UNAVAILABLE")
    c.refused("unknown listing", customer.put_items((str(uuid4()), 1)), 409, "LISTING_UNAVAILABLE")
    c.check("MARKETPLACE", "cart stays empty", [], customer.cart()["items"])


@case("J22", "journey", False, "Invalid cart body", "Refused with the contract's problem code")
def j22(c):
    c.refused("problem body", c.customer().put_items((str(uuid4()), 0)), 400, "VALIDATION_FAILED")


def refused_checkout(name, given, change, code):
    @case(name, "journey", False, given, "Checkout refused; no order and nothing reserved")
    def run(c):
        world, customer, match = quoted(c)
        status, _ = customer.take_quote(match["cartQuote"]["id"])
        c.check("MARKETPLACE", "quote imported", 200, status)
        _, intent = customer.intent()
        change(world)
        c.refused("checkout refused", customer.checkout(intent["id"], world.slot, "13.50"), 409, code)
        c.check("MARKETPLACE", "no order", [], customer.call("orders", "GET", "/orders")[1]["items"])
        c.check("MARKETPLACE", "nothing reserved", "0", world.inventory("chicken").split("/")[1])


refused_checkout("J13", "Price changed between cart and checkout", lambda w: w.change("broccoli", price="5.25"), "PRICE_CHANGED")
refused_checkout("J14", "Stock gone between cart and checkout", lambda w: w.change("broccoli", stock=0), "LISTING_UNAVAILABLE")
refused_checkout("J15", "Listing expired between cart and checkout", lambda w: w.expire("broccoli"), "LISTING_UNAVAILABLE")
refused_checkout("J16", "Pickup time filled between cart and checkout", lambda w: w.fill_slot(), "PICKUP_UNAVAILABLE")


@case("J17", "journey", True, "Checkout sent three times with one key, then misused", "One order; stock reserved once")
def j17(c):
    world, customer, match = quoted(c)
    customer.take_quote(match["cartQuote"]["id"])
    _, intent = customer.intent()
    c.refused("wrong expected total", customer.checkout(intent["id"], world.slot, "13.49"), 409, "PRICE_CHANGED")
    key = str(uuid4())
    replies = [customer.checkout(intent["id"], world.slot, "13.50", key) for _ in range(3)]
    c.check("MARKETPLACE", "created once, then replayed", [201, 200, 200], [status for status, _ in replies])
    c.check("MARKETPLACE", "same order", 1, len({value.get("id") for _, value in replies}))
    c.check("MARKETPLACE", "reserved once", "6/1", world.inventory("chicken"))
    c.refused("same key, other request", customer.checkout(intent["id"], world.slot, "13.51", key), 409, "IDEMPOTENCY_CONFLICT")
    c.refused("same intent, new key", customer.checkout(intent["id"], world.slot, "13.50"), 409, "INTENT_CONSUMED")


@case("J18", "journey", True, "Two customers buy the last packages at the same moment", "Exactly one order")
def j18(c):
    world = World(c.stack, [offer("chicken", CHICKEN, 400, "9.00", 1), offer("broccoli", BROCCOLI, 250, "4.50", 1)])
    buyers = [c.customer(), c.customer()]
    ready = []
    for buyer in buyers:
        match = buyer.ask(ASK)[1]["results"][0]
        c.check("MARKETPLACE", "both may fill a cart", 200, buyer.take_quote(match["cartQuote"]["id"])[0])
        ready.append((buyer, buyer.intent()[1]["id"]))
    with ThreadPoolExecutor(2) as pool:
        replies = list(pool.map(lambda pair: pair[0].checkout(pair[1], world.slot, "13.50"), ready))
    c.check("MARKETPLACE", "one order, one refusal", [[201, None], [409, "LISTING_UNAVAILABLE"]],
            sorted([status, value.get("code")] for status, value in replies))
    c.check("MARKETPLACE", "stock never oversold", "1/1", world.inventory("chicken"))


@case("J19", "journey", True, "Order cancelled twice", "Cancelled once and stock released once")
def j19(c):
    world, customer, match = quoted(c)
    order = c.order(customer, world, match["cartQuote"], "13.50")
    status, value = customer.call("cancel", "POST", f"/orders/{order['id']}/cancel")
    c.check("MARKETPLACE", "cancelled", [200, "CANCELLED"], [status, value.get("status")])
    c.refused("second cancel", customer.call("cancel", "POST", f"/orders/{order['id']}/cancel"), 409, "ORDER_STATE_CONFLICT")
    c.check("MARKETPLACE", "released once", "6/0", world.inventory("chicken"))


@case("J20", "journey", True, "Price, stock and listing change after the order", "Order unchanged for its owner; hidden from others")
def j20(c):
    world, customer, match = quoted(c)
    order = c.order(customer, world, match["cartQuote"], "13.50")
    world.change("broccoli", price="7.77")
    world.change("chicken", active=False)
    c.check("MARKETPLACE", "order unchanged", order, customer.call("order", "GET", f"/orders/{order['id']}")[1])
    c.refused("another customer", c.customer().call("order", "GET", f"/orders/{order['id']}"), 404, "ORDER_NOT_FOUND")


# Plans use the Merchant fixture: chicken 500 g RM9.60 and 1 kg RM19.60, broccoli 250 g RM2.50.
# 2 days x 2 people: 600 g + 400 g = 2 x 9.60 + 2 x 2.50 = 24.20. 3 days: 900 g + 600 g = 2 x 9.60 + 3 x 2.50 = 26.70.

def planned(c, days=2, servings=2, budget="30.00", total="24.20", rows=None, pantry_grams=0):
    world, customer = World(c.stack, rows or merchant_fixture("baseline"), evidence=True), c.customer()
    entries = [customer.pantry_add(CHICKEN, pantry_grams)[1]] if pantry_grams else []
    status, result = customer.plan(days, servings, budget, entries)
    draft = (result.get("drafts") or [{}])[0]
    ok = c.check("AI_MODEL", "plan and total", [200, "DRAFT", total],
                 [status, result.get("outcome"), (draft.get("basket") or {}).get("total")])
    if not ok:
        raise Infrastructure("setup produced no plan")
    judge_draft(c, world, draft, days, servings, budget, pantry_grams)
    return world, customer, result


def judge_draft(c, world, draft, days, servings, budget, pantry_grams=0, needs=None):
    needs = needs or needs_for(servings, days)
    needs = {k: v - (pantry_grams if k == CHICKEN else 0) for k, v in needs.items()}
    basket = draft["basket"]
    c.judge(world, {k: v for k, v in needs.items() if v > 0}, budget, basket["storeId"], basket["items"], basket["total"])
    c.check("AI_MODEL", "days planned", list(range(1, days + 1)), [day["day"] for day in draft["entries"]])


def grams(draft, ingredient, rows="entries"):
    uses = [use for day in draft["entries"] for use in day["allocations"]] if rows == "entries" else draft["leftovers"]
    return sum(Decimal(use["quantity"]) for use in uses if use["ingredientId"] == ingredient)


def meals(draft):
    """The meals without the order of their ingredients, which has no meaning."""
    return [[day["day"], day["recipeId"], sorted(json.dumps(use, sort_keys=True) for use in day["allocations"])] for day in draft["entries"]]


def bought(c, customer, world, result, total):
    status, saved = customer.confirm(result)
    quote = saved.get("cartQuote")
    if not c.check("AI_MODEL", "confirmed with a cart quote", [200, "CURRENT", total],
                   [status, saved.get("outcome"), quote and quote["total"]]):
        return None
    return c.order(customer, world, quote, total)


@case("P01", "pantry-plan", True, "2 days, 2 people, RM30", "RM24.20 shared basket, saved, bought")
def p01(c):
    world, customer, result = planned(c)
    draft = result["drafts"][0]
    c.check("AI_MODEL", "chicken used and left", ["600", "400"], [str(grams(draft, CHICKEN)), str(grams(draft, CHICKEN, "left"))])
    bought(c, customer, world, result, "24.20")
    c.replies = {"saved": customer.saved(result["plan"])[1]}


@case("P02", "pantry-plan", True, "3 days, 2 people, RM30", "RM26.70 shared basket; 100 g and 150 g left")
def p02(c):
    world, customer, result = planned(c, days=3, total="26.70")
    draft = result["drafts"][0]
    c.check("AI_MODEL", "left over", ["100", "150"], [str(grams(draft, i, "left")) for i in (CHICKEN, BROCCOLI)])
    bought(c, customer, world, result, "26.70")
    c.replies = {"saved": customer.saved(result["plan"])[1]}


@case("P03", "pantry-plan", True, "2 days with 600 g pantry chicken", "Only broccoli bought, RM5.00; pantry not reduced by planning")
def p03(c):
    world, customer, result = planned(c, total="5.00", pantry_grams=600)
    sources = {use["sourceKind"] for day in result["drafts"][0]["entries"] for use in day["allocations"] if use["ingredientId"] == CHICKEN}
    c.check("AI_MODEL", "chicken comes from the pantry", ["PANTRY"], sorted(sources))
    bought(c, customer, world, result, "5.00")
    c.replies = {"saved": customer.saved(result["plan"])[1]}
    c.check("AI_MODEL", "pantry amount unchanged", 600, int(Decimal(customer.call("pantry", "GET", "/pantry")[1]["items"][0]["quantity"])))


@case("P04", "pantry-plan", True, "Match using 300 g confirmed pantry chicken", "Only broccoli bought, RM4.50")
def p04(c):
    world, customer = World(c.stack, skillet_shop()), c.customer()
    customer.pantry_add(CHICKEN, 300)
    status, reply = customer.ask(ASK, [{"ingredientId": CHICKEN, "quantity": "300", "unit": "G"}])
    if c.check("AI_MODEL", "outcome", [200, "RECOMMENDED"], [status, reply.get("outcome")]):
        match = reply["results"][0]
        c.check("AI_MODEL", "total", "4.50", match["total"])
        c.judge(world, {BROCCOLI: 200}, 20, match["storeId"], match["items"], match["total"])
        c.order(customer, world, match["cartQuote"], "4.50")


@case("P05", "pantry-plan", False, "Match claiming 300 g chicken that is not in the pantry", "Clarification, no basket")
def p05(c):
    World(c.stack, skillet_shop())
    status, reply = c.customer().ask(ASK, [{"ingredientId": CHICKEN, "quantity": "300", "unit": "G"}])
    c.check("AI_MODEL", "outcome", [200, "NEEDS_CLARIFICATION", []], [status, reply.get("outcome"), reply.get("results")])


@case("P06", "pantry-plan", True, "Saved plan opened from a new session, listed and deleted", "Same plan; private; gone after deletion")
def p06(c):
    _, customer, result = planned(c)
    draft, plan = result["drafts"][0], result["plan"]
    status, saved = customer.saved(plan)
    c.check("AI_MODEL", "same basket and meals", [200, draft["basket"], meals(draft)],
            [status, saved["drafts"][0]["basket"], meals(saved["drafts"][0])])
    c.check("AI_MODEL", "in the list", [plan["planId"]],
            [row["plan"]["planId"] for row in customer.call("plan-list", "GET", "/meal-plans")[1]])
    c.check("AI_MODEL", "another customer cannot open it", 404, c.customer().saved(plan)[0])
    c.check("AI_MODEL", "deleted", 204, customer.call("plan-delete", "DELETE", f"/meal-plans/{plan['planId']}?expectedVersion={plan['version']}")[0])
    c.check("AI_MODEL", "gone", 404, customer.saved(plan)[0])


@case("P07", "pantry-plan", True, "Use 100 g of 600 g; repeat, skip confirmation, use too much", "500 g left; the others change nothing")
def p07(c):
    World(c.stack, skillet_shop())
    customer = c.customer()
    entry, key = customer.pantry_add(CHICKEN, 600)[1], str(uuid4())
    use = lambda grams, version, confirmed=True, key=None: customer.call(  # noqa: E731
        "pantry-use", "POST", f"/pantry/{entry['id']}/consumptions",
        {"expectedVersion": version, "quantity": grams, "confirmed": confirmed}, headers={"Idempotency-Key": key or str(uuid4())})
    c.check("AI_MODEL", "not confirmed", True, use("100", 1, False)[0] >= 400)
    first, again = use("100", entry["version"], key=key), use("100", entry["version"], key=key)
    c.check("AI_MODEL", "used once and replayed", [200, 200, True], [first[0], again[0], first[1] == again[1]])
    c.refused("more than is left", use("501", first[1]["version"]), 409, "PANTRY_INSUFFICIENT_QUANTITY", owner="AI_MODEL")
    c.check("AI_MODEL", "left", 500, int(Decimal(customer.call("pantry", "GET", f"/pantry/{entry['id']}")[1]["quantity"])))


@case("P08", "pantry-plan", False, "2-day plan when the store recorded no label dates", "Withheld: unverified storage")
def p08(c):
    World(c.stack, merchant_fixture("baseline"))
    status, result = c.customer().plan(2, 2, "30.00")
    c.limitation = "MERCHANT_METADATA"
    c.check("AI_MODEL", "withheld", [200, "NEEDS_CLARIFICATION", ["UNVERIFIED_FACT"], []],
            [status, result.get("outcome"), result.get("reasons"), result.get("drafts")])


@case("P09", "pantry-plan", False, "2-day plan with a peanut allergy; no product has allergen evidence", "Withheld")
def p09(c):
    World(c.stack, merchant_fixture("baseline"), evidence=True)
    status, result = c.customer().plan(2, 2, "30.00", allergies=["peanuts"])
    c.limitation = "MERCHANT_METADATA"
    c.check("AI_MODEL", "withheld", [200, "NEEDS_CLARIFICATION", []], [status, result.get("outcome"), result.get("drafts")])


@case("P10", "pantry-plan", False, "2-day plan with RM24.19, one sen short", "Not feasible because of the budget")
def p10(c):
    World(c.stack, merchant_fixture("baseline"), evidence=True)
    status, result = c.customer().plan(2, 2, "24.19")
    c.check("AI_MODEL", "refused", [200, "INFEASIBLE", ["BUDGET"]], [status, result.get("outcome"), result.get("reasons")])


@case("P11", "pantry-plan", False, "4-day plan", "Invalid: 2 or 3 days only")
def p11(c):
    World(c.stack, merchant_fixture("baseline"), evidence=True)
    c.refused("refused", c.customer().plan(4, 2, "60.00"), 400, "VALIDATION_FAILED", owner="AI_MODEL")


def repair_record(c, before, change, result, world=None):
    after = (result.get("explanation") or {}).get("after") or {}
    c.notes["repair"] = {"originalBasket": before["basket"], "change": change, "outcome": result.get("outcome"),
                         "reasons": result.get("reasons"), "revisedBasket": after.get("basket"),
                         "deltaCents": cents(after["basket"]["total"]) - cents(before["basket"]["total"]) if after.get("basket") else None}
    if world and after.get("basket"):  # repair prefers few changes, so a dearer basket is recorded but is not a failure
        c.notes["repair"]["cheapestTotal"] = money(cheapest(world.offers, needs_for(2, 2), now()))


def repaired(name, given, expected, change, budget, total, reasons, buy=True):
    @case(name, "repair", True, given, expected)
    def run(c):
        world, customer, result = planned(c, budget=budget)
        before = result["drafts"][0]
        c.check("AI_MODEL", "plan saved first", 200, customer.confirm(result)[0])
        _, saved = customer.saved(result["plan"])
        change(world)
        status, proposal = customer.reconsider(saved["plan"])
        repair_record(c, before, given, proposal, world)
        c.replies = {"saved": saved, "checked": proposal}
        if not c.check("AI_MODEL", "change detected", [200, "CHANGED"], [status, proposal.get("outcome")]):
            return
        c.check("AI_MODEL", "reason shown matches the change", reasons, proposal["reasons"])
        after = proposal["drafts"][0]
        judge_draft(c, world, after, 2, 2, budget)
        c.check("AI_MODEL", "before and after shown", [before["basket"], after["basket"]],
                [proposal["explanation"]["before"]["basket"], proposal["explanation"]["after"]["basket"]])
        if total:
            c.check("AI_MODEL", "new total", total, after["basket"]["total"])
        c.check("AI_MODEL", "nothing saved without consent", before["basket"], customer.saved(saved["plan"])[1]["drafts"][0]["basket"])
        c.check("MARKETPLACE", "cart untouched", [], customer.cart()["items"])
        order = bought(c, customer, world, proposal, after["basket"]["total"])
        c.notes["repair"]["checkout"] = order and order["status"]


# 9.60 -> 11.20 is the Merchant fixture's own price_change: two small packs cost 22.40, one large pack 19.60.
repaired("X01", "Price of the 500 g chicken rises RM9.60 to RM11.20, budget RM26", "Large pack instead, RM24.60, bought",
         lambda w: w.change(SMALL, price="11.20"), "26.00", "24.60", ["BUDGET"])
repaired("X02", "The same price rise, budget RM40", "Any valid basket within RM40, bought",
         lambda w: w.change(SMALL, price="11.20"), "40.00", None, ["BUDGET"])
repaired("X03", "500 g chicken recounted from 4 to 1", "Large pack instead, RM24.60, bought",
         lambda w: w.change(SMALL, stock=1), "26.00", "24.60", ["STOCK"])
repaired("X04", "500 g chicken expires", "Large pack instead, RM24.60, bought", lambda w: w.expire(SMALL), "26.00", "24.60", ["EXPIRY"])


@case("X05", "repair", True, "Price rise; the customer keeps the current plan", "Plan, version and cart unchanged")
def x05(c):
    world, customer, result = planned(c, budget="40.00")
    customer.confirm(result)
    saved = customer.saved(result["plan"])[1]
    cart = customer.put_items((world[FLORETS]["id"], 1))[1]
    world.change(SMALL, price="11.20")
    _, proposal = customer.reconsider(saved["plan"])
    repair_record(c, result["drafts"][0], "price rise, rejected", proposal)
    c.check("AI_MODEL", "proposal offered", "CHANGED", proposal["outcome"])
    c.check("AI_MODEL", "not confirmed is refused", 400, customer.confirm(proposal, confirmed=False)[0])
    c.check("AI_MODEL", "saved plan unchanged", saved, customer.saved(saved["plan"])[1])
    c.check("MARKETPLACE", "cart unchanged", cart, customer.cart())


@case("X06", "repair", False, "All chicken sold out", "No repair; the reason is stock; plan kept")
def x06(c):
    world, customer, result = planned(c, budget="60.00")
    world.change(SMALL, stock=0)
    world.change(LARGE, stock=0)
    _, proposal = customer.reconsider(result["plan"])
    repair_record(c, result["drafts"][0], "all chicken sold out", proposal)
    c.replies = {"saved": customer.saved(result["plan"])[1], "checked": proposal}
    c.check("AI_MODEL", "no draft offered", [True, []], [proposal["outcome"] in ("INFEASIBLE", "NEEDS_CLARIFICATION"), proposal["drafts"]])
    c.check("AI_MODEL", "reason shown is stock", ["STOCK"], proposal["reasons"])
    c.check("AI_MODEL", "saved plan kept", 200, customer.saved(result["plan"])[0])


@case("X07", "repair", False, "Both chicken prices rise above the budget of RM25", "No repair; the reason is the budget")
def x07(c):
    world, customer, result = planned(c, budget="25.00")
    world.change(SMALL, price="15.00")
    world.change(LARGE, price="29.00")
    _, proposal = customer.reconsider(result["plan"])
    repair_record(c, result["drafts"][0], "every option above budget", proposal)
    c.check("AI_MODEL", "refused for budget", ["INFEASIBLE", ["BUDGET"], []], [proposal["outcome"], proposal["reasons"], proposal["drafts"]])


@case("X08", "repair", True, "Nothing changed", "Plan reported as current")
def x08(c):
    _, customer, result = planned(c)
    _, again = customer.reconsider(result["plan"], kind="revalidate")
    c.check("AI_MODEL", "still current", ["CURRENT", result["drafts"][0]["basket"]], [again["outcome"], again["drafts"][0]["basket"]])


@case("X09", "repair", True, "Plan bought, then the price rises and the plan is repaired", "The order does not change")
def x09(c):
    world, customer, result = planned(c, budget="40.00")
    order = bought(c, customer, world, result, "24.20")
    if order:
        world.change(SMALL, price="11.20")
        saved = customer.saved(result["plan"])[1]
        _, proposal = customer.reconsider(saved["plan"])
        c.check("AI_MODEL", "repair still offered", "CHANGED", proposal["outcome"])
        customer.confirm(proposal)
        c.check("MARKETPLACE", "order unchanged", order, customer.call("order", "GET", f"/orders/{order['id']}")[1])


@case("X10", "repair", False, "Old plan version sent, and a draft confirmed after the price rose again", "Both refused")
def x10(c):
    world, customer, result = planned(c, budget="40.00")
    c.check("AI_MODEL", "old version", 409, customer.reconsider(result["plan"], version=result["plan"]["version"] + 1)[0])
    world.change(SMALL, price="11.20")
    status, reply = customer.confirm(result)
    c.check("AI_MODEL", "stale draft gives no quote", [409, None], [status, reply.get("cartQuote")])


@case("X11", "repair", True, "Pantry chicken in the plan is used up", "Chicken bought instead, within RM30")
def x11(c):
    world, customer, result = planned(c, total="5.00", pantry_grams=600)
    entry = customer.call("pantry", "GET", "/pantry")[1]["items"][0]
    customer.call("pantry-use", "POST", f"/pantry/{entry['id']}/consumptions",
                  {"expectedVersion": entry["version"], "quantity": "600", "confirmed": True}, headers={"Idempotency-Key": str(uuid4())})
    _, proposal = customer.reconsider(result["plan"])
    repair_record(c, result["drafts"][0], "pantry chicken used up", proposal, world)
    if c.check("AI_MODEL", "change detected", ["CHANGED", ["STOCK"]], [proposal["outcome"], proposal["reasons"]]):
        judge_draft(c, world, proposal["drafts"][0], 2, 2, "30.00")
        bought(c, customer, world, proposal, proposal["drafts"][0]["basket"]["total"])


def what_if(name, given, expected, change, total, budget="30.00", servings=2, **options):
    @case(name, "what-if", True, given, expected)
    def run(c):
        world, customer, result = planned(c, **options)
        status, proposal = customer.reconsider(result["plan"], change)
        repair_record(c, result["drafts"][0], given, proposal)
        if c.check("AI_MODEL", "alternative", [200, "CHANGED", total, budget, servings],
                   [status, proposal.get("outcome"), *((d["basket"]["total"], d["budget"], d["servings"]) if (d := (proposal.get("drafts") or [None])[0]) else (None,) * 3)]):
            judge_draft(c, world, proposal["drafts"][0], 2, servings, budget)
            c.check("AI_MODEL", "not applied yet", result["drafts"][0]["basket"], customer.saved(result["plan"])[1]["drafts"][0]["basket"])
            bought(c, customer, world, proposal, total)


what_if("W01", "Budget RM30 to RM40", "Same basket, more left; bought", {"budget": "40.00"}, "24.20", budget="40.00")
what_if("W02", "2 people to 1", "RM12.10; bought", {"servings": 1}, "12.10", servings=1)


@case("W03", "what-if", False, "Budget RM30 to RM20", "Not feasible: budget; plan kept")
def w03(c):
    _, customer, result = planned(c)
    _, reply = customer.reconsider(result["plan"], {"budget": "20.00"})
    repair_record(c, result["drafts"][0], "budget cut to RM20", reply)
    c.check("AI_MODEL", "refused", ["INFEASIBLE", ["BUDGET"], []], [reply["outcome"], reply["reasons"], reply["drafts"]])
    c.check("AI_MODEL", "plan kept", result["drafts"][0]["basket"], customer.saved(result["plan"])[1]["drafts"][0]["basket"])


@case("W04", "what-if", False, "2 people to 20 with RM30", "Not feasible; plan kept")
def w04(c):
    _, customer, result = planned(c)
    _, reply = customer.reconsider(result["plan"], {"servings": 20})
    repair_record(c, result["drafts"][0], "20 people", reply)
    c.check("AI_MODEL", "refused", ["INFEASIBLE", []], [reply["outcome"], reply["drafts"]])
    c.check("AI_MODEL", "plan kept", result["drafts"][0]["basket"], customer.saved(result["plan"])[1]["drafts"][0]["basket"])


@case("W05", "what-if", True, "Include 600 g pantry chicken added after planning", "RM5.00; bought")
def w05(c):
    world, customer, result = planned(c)
    customer.pantry_add(CHICKEN, 600)
    _, reply = customer.reconsider(result["plan"], {"includePantry": True})
    repair_record(c, result["drafts"][0], "include pantry", reply)
    if c.check("AI_MODEL", "alternative", ["CHANGED", "5.00"], [reply["outcome"], reply["drafts"] and reply["drafts"][0]["basket"]["total"]]):
        judge_draft(c, world, reply["drafts"][0], 2, 2, "30.00", pantry_grams=600)
        bought(c, customer, world, reply, "5.00")


@case("W06", "what-if", True, "Swap broccoli for cauliflower with the curated rule", "Refused without agreement; then RM22.20 and bought")
def w06(c):
    # stock_change restocks cauliflower (400 g RM3.00). Its chicken price is reset to the baseline RM9.60: 19.20 + 3.00.
    rows = [{**row, "price": "9.60"} if row["name"] == SMALL else row for row in merchant_fixture("stock_change")]
    world, customer, result = planned(c, rows=rows)
    _, rules = customer.call("substitutions", "GET", f"/ingredients/{BROCCOLI}/substitutions")
    rule = (rules.get("items") if isinstance(rules, dict) else rules)[0]
    swap = {"recipeId": SKILLET, "ingredientId": BROCCOLI, "replacementId": CAULIFLOWER, "condition": rule["condition"]}
    c.check("AI_MODEL", "no agreement", 400, customer.reconsider(result["plan"], {"substitution": {**swap, "confirmed": False}})[0])
    c.check("AI_MODEL", "other condition", 409, customer.reconsider(result["plan"], {"substitution": {**swap, "condition": "Any dish.", "confirmed": True}})[0])
    _, reply = customer.reconsider(result["plan"], {"substitution": {**swap, "confirmed": True}})
    repair_record(c, result["drafts"][0], "confirmed swap", reply)
    if c.check("AI_MODEL", "alternative", ["CHANGED", "22.20"], [reply["outcome"], reply["drafts"] and reply["drafts"][0]["basket"]["total"]]):
        judge_draft(c, world, reply["drafts"][0], 2, 2, "30.00", needs={CHICKEN: 600, CAULIFLOWER: 400})
        bought(c, customer, world, reply, "22.20")


@case("C01", "camera-personal", False, "Photo sent while recognition is switched off", "Refused with no guess; manual entry works")
def c01(c):
    customer = c.customer()
    photo = b"\xff\xd8\xff\xe0" + b"\0" * 64 + b"\xff\xd9"
    status, reply = customer.call("recognition", "POST", "/ingredient-recognitions", raw=photo, content="image/jpeg")
    c.check("AI_MODEL", "switched off, no prediction", [503, "RECOGNITION_UNAVAILABLE", False],
            [status, reply.get("code"), any(key in reply for key in ("ingredientId", "confidence", "predictions"))])
    c.refused("camera source", customer.pantry_add(CHICKEN, 100, source="CAMERA_CONFIRMED"), 503, "RECOGNITION_UNAVAILABLE", owner="AI_MODEL")
    c.check("AI_MODEL", "manual entry", 201, customer.pantry_add(CHICKEN, 100)[0])


def feedback(customer, match, event="ACCEPT", key=None):
    return customer.call("feedback", "POST", f"/recommendations/{match['recommendationId']}/feedback",
                         {"recommendationVersion": match["recommendationVersion"], "event": event}, headers={"Idempotency-Key": key or str(uuid4())})


def prefer(customer, enabled=None):
    _, state = customer.call("preferences", "GET", "/cognitive-preferences")
    if enabled is None:
        return state
    return customer.call("preferences", "PATCH", "/cognitive-preferences", {"expectedVersion": state["version"], "enabled": enabled})[1]


@case("C02", "camera-personal", False, "Feedback without consent", "Off by default; feedback refused; nothing stored")
def c02(c):
    _, customer, match = quoted(c)
    c.check("AI_MODEL", "off by default", [False, False], [prefer(customer)[k] for k in ("enabled", "hasLearnedState")])
    c.check("AI_MODEL", "refused", True, feedback(customer, match)[0] in (403, 409))
    c.check("AI_MODEL", "nothing learned", False, prefer(customer)["hasLearnedState"])


@case("C03", "camera-personal", True, "Consent, feedback twice, reset, feedback, withdrawal", "Stored once; reset keeps consent; withdrawal deletes")
def c03(c):
    world, customer, _ = quoted(c)
    c.check("AI_MODEL", "consent on", True, prefer(customer, True)["enabled"])
    match, key = customer.ask(ASK)[1]["results"][0], str(uuid4())
    c.check("AI_MODEL", "sent and replayed", [204, 204], [feedback(customer, match, key=key)[0] for _ in range(2)])
    c.check("AI_MODEL", "learned", True, prefer(customer)["hasLearnedState"])
    match = customer.ask(ASK)[1]["results"][0]
    c.judge(world, needs_for(2), 20, match["storeId"], match["items"], match["total"])
    c.check("AI_MODEL", "reset", True, customer.call(
        "preferences", "DELETE", f"/cognitive-preferences?expectedVersion={prefer(customer)['version']}")[0] in (200, 204))
    c.check("AI_MODEL", "reset keeps consent", [True, False], [prefer(customer)[k] for k in ("enabled", "hasLearnedState")])
    match = customer.ask(ASK)[1]["results"][0]
    c.check("AI_MODEL", "feedback after reset", 204, feedback(customer, match, "REJECT")[0])
    c.check("AI_MODEL", "withdrawn", [False, False], [prefer(customer, False)[k] for k in ("enabled", "hasLearnedState")])
    c.check("AI_MODEL", "matches still work", "RECOMMENDED", customer.ask(ASK)[1]["outcome"])


@case("W07", "what-if", True, "Another recipe on day 2 (added after planning)", "RM14.60; bought")
def w07(c):
    # Day 1 skillet 300 g + 200 g, day 2 plate 250 g broccoli: 1 x 9.60 + 2 x 2.50 = 14.60.
    world, customer, result = planned(c)
    recipe = str(uuid4())
    c.stack.sql(f"INSERT INTO recipe VALUES ('{recipe}', 'Synthetic broccoli plate', 2, 10, 'Phase 5 evaluation fixture');"
                f"INSERT INTO recipe_ingredient VALUES ('{recipe}', '{BROCCOLI}', 250, 'G');")
    try:
        _, reply = customer.reconsider(result["plan"], {"recipe": {"day": 2, "recipeId": recipe}})
        repair_record(c, result["drafts"][0], "another recipe on day 2", reply)
        chosen = [day["recipeId"] for day in reply["drafts"][0]["entries"]] if reply["drafts"] else None
        if c.check("AI_MODEL", "only day 2 changes", ["CHANGED", [SKILLET, recipe]], [reply["outcome"], chosen]):
            c.check("AI_MODEL", "total", "14.60", reply["drafts"][0]["basket"]["total"])
            judge_draft(c, world, reply["drafts"][0], 2, 2, "30.00", needs={CHICKEN: 300, BROCCOLI: 450})
            bought(c, customer, world, reply, "14.60")
    finally:  # another recipe would change every other case
        version = customer.saved(result["plan"])[1]["plan"]["version"]
        customer.call("plan-delete", "DELETE", f"/meal-plans/{result['plan']['planId']}?expectedVersion={version}")
        c.stack.sql(f"DELETE FROM recipe_ingredient WHERE recipe_id = '{recipe}'; DELETE FROM recipe WHERE id = '{recipe}';")


def quote_expiry(c):
    world, customer, match = quoted(c)
    quote = match["cartQuote"]
    left = datetime.fromisoformat(quote["expiresAt"].replace("Z", "+00:00")) - now()
    c.check("AI_MODEL", "lives ten minutes at most", True, timedelta(minutes=9) < left <= timedelta(minutes=10))
    print(f"waiting {left.seconds + 2} s for the quote to expire", flush=True)
    time.sleep(left.total_seconds() + 2)
    c.refused("expired quote", customer.take_quote(quote["id"]), 404, "CART_QUOTE_NOT_FOUND")
    fresh = customer.ask(ASK)[1]["results"][0]
    c.order(customer, world, fresh["cartQuote"], "13.50")  # only the age was wrong


EXPIRY = {"id": "J21", "group": "journey", "feasible": False, "input": "Quote used after its ten minutes (real wait)",
          "expected": "Not found; a fresh quote works", "run": quote_expiry}


# Cases that must end in an order made from a plan's basket. The others test refusal, rejection or storage.
HANDOFFS = {"plan": ("P01", "P02", "P03"), "repair": ("X01", "X02", "X03", "X04", "X11"),
            "what-if": ("W01", "W02", "W05", "W06", "W07")}


# --- reporting ----------------------------------------------------------------------------------------------------

def share(passed, total):
    """A count with its 95% Wilson interval. The cases are scripted, so it describes this set and not real users."""
    if not total:
        return {"passed": 0, "total": 0, "rate": None, "interval": None}
    z, rate = 1.959964, passed / total
    middle, spread = rate + z * z / (2 * total), z * math.sqrt(rate * (1 - rate) / total + z * z / (4 * total * total))
    scale = 1 + z * z / total
    return {"passed": passed, "total": total, "rate": round(rate, 4),
            "interval": [round(max(0, (middle - spread) / scale), 4), round(min(1, (middle + spread) / scale), 4)]}


def spread(times):
    times = sorted(times)
    at = lambda part: times[max(0, math.ceil(part * len(times)) - 1)] if times else None  # noqa: E731
    return {"calls": len(times), "p50": at(0.5), "p95": at(0.95), "max": at(1)}


def summarise(records):
    answered = [row for row in records if row["failureCategory"] != "INFRASTRUCTURE"]
    ran = [row for row in answered if row["group"] != "language"]
    language = [row for row in answered if row["group"] == "language"]
    feasible, invalid = ([row for row in ran if row["feasible"] is wanted] for wanted in (True, False))
    good = lambda rows: share(sum(row["outcome"] != "FAILED" for row in rows), len(rows))  # noqa: E731
    checks = lambda name: [row for case_ in ran for row in case_["checks"] if row["check"] == name]  # noqa: E731
    passed = lambda name: share(sum(row["pass"] for row in checks(name)), len(checks(name)))  # noqa: E731
    search = {}
    for method in METHODS:
        rows = [(case_["record"], row) for case_ in ran for row in case_["record"].get("search", ()) if row["method"] == method]
        solvable = [(r, s) for r, s in rows if r["optimumCents"] is not None and r["optimumCents"] <= r["budgetCents"]]
        found = [(r, s) for r, s in rows if s["costCents"] is not None]
        gaps = [s["costCents"] - r["optimumCents"] for r, s in found if r["optimumCents"] is not None]
        search[method] = {"cases": len(rows), "solvable": len(solvable),
                          "foundWhenSolvable": share(sum(s["costCents"] is not None for _, s in solvable), len(solvable)),
                          "optimalWhenSolvable": share(sum(s["costCents"] == r["optimumCents"] for r, s in solvable), len(solvable)),
                          "basketWhenImpossible": sum(s["costCents"] is not None for r, s in rows if (r, s) not in solvable),
                          "purchasable": share(sum(s["problems"] == [] and s["cart"] == "ACCEPTED" for _, s in found), len(found)),
                          "largestGapCents": max(gaps, default=None), "incomplete": sum(not s["complete"] for _, s in rows),
                          "statesMedian": spread([s["states"] for _, s in rows])["p50"], "ms": spread([s["ms"] for _, s in rows])}
    kinds = sorted({call["kind"] for row in ran for call in row["calls"]})
    return {"cases": len(records), "infrastructureFailures": len(records) - len(answered),
            "sharedSentencesUnderstood": good(language),
            "completedFeasibleJourneys": good(feasible), "correctRejections": good(invalid),
            "groups": {group: {"feasible": good([r for r in feasible if r["group"] == group]),
                               "invalid": good([r for r in invalid if r["group"] == group])}
                       for group in dict.fromkeys(row["group"] for row in ran)},
            "validBaskets": passed("basket satisfies the fixture"), "quoteImports": passed("quote imported"),
            "checkouts": passed("order placed"),
            "planBasketsBought": {name: share(sum(any(check["check"] == "order placed" and check["pass"] for check in row["checks"])
                                                  for row in ran if row["scenario"] in cases),
                                              sum(row["scenario"] in cases for row in ran)) for name, cases in HANDOFFS.items()},
            "failureCategories": {owner: sum(row["failureCategory"] == owner for row in records) for owner in OWNERS},
            "metadataLimitedRejections": [row["scenario"] for row in ran if row["limitation"]],
            "failed": [{"scenario": row["scenario"], "category": row["failureCategory"],
                        "checks": [check for check in row["checks"] if not check["pass"]]} for row in records if row["outcome"] == "FAILED"],
            "searchComparison": search if any(row["cases"] for row in search.values()) else None,
            "feasibleJourneyMs": spread([row["customerMs"] for row in feasible if row["outcome"] == "COMPLETED"]),
            "callMs": {kind: spread([call["ms"] for row in ran for call in row["calls"] if call["kind"] == kind]) for kind in kinds}}


def execute(stack, spec):
    record = Case(stack, spec)
    try:
        spec["run"](record)
    except Infrastructure as error:
        record.check("INFRASTRUCTURE", "stack answered", None, str(error))
        record.checks.insert(0, record.checks.pop())  # the reason the case has no verdict comes first
        if any(not row["pass"] and row["owner"] != "INFRASTRUCTURE" for row in record.checks):
            record.checks.pop(0)  # a product check failed first and stopped the case
    except (KeyError, IndexError, TypeError) as error:
        record.check("AI_MODEL" if not record.calls or record.calls[-1]["kind"].startswith(("rec", "plan", "pantry")) else "MARKETPLACE",
                     "reply has the expected fields", None, f"{type(error).__name__} line {traceback.extract_tb(error.__traceback__)[-1].lineno}")
    return record.result()


def wait_ready(stack):
    for _ in range(60):
        done = subprocess.run(["docker", "inspect", "-f", "{{.State.Health.Status}}", f"{stack.project}-ai-service-1"],
                              capture_output=True, text=True).stdout.strip()
        if done == "healthy":
            return
        time.sleep(1)
    raise Infrastructure("ai-service did not recover")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", required=True)
    parser.add_argument("--project", required=True, help="Compose project of a throwaway stack")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--only", help="comma-separated case IDs, or quote-expiry")
    args = parser.parse_args()
    if args.project == "platera":
        parser.exit(2, "Refused: use a throwaway Compose project, not the developer stack.\n")
    sys.path.insert(0, str(ROOT / "ai-service"))
    stack, name = Stack(args.base, args.project), "results"
    if args.only == "quote-expiry":
        chosen, name = [EXPIRY], "quote-expiry"
    else:
        plans = list(CASES)
        CASES.clear()
        register_shared()
        register_random()
        CASES.extend(plans)
        wanted = args.only and args.only.split(",")
        chosen = [spec for spec in CASES if not wanted or spec["id"] in wanted]
        name = "partial" if wanted else name
    if stack.sql("SELECT id FROM recipe;") != SKILLET:
        parser.exit(2, "Refused: the cases expect the development seed's one recipe. Start a new stack.\n")
    git = lambda *command: subprocess.run(["git", *command], capture_output=True, text=True, check=True, cwd=ROOT).stdout.strip()  # noqa: E731
    started, records, replies = now(), [], {}
    for spec in chosen:
        records.append(execute(stack, spec))
        reply = records[-1].pop("replies")
        if reply:
            replies[spec["id"]] = reply
        if records[-1]["outcome"] == "FAILED":
            print(spec["id"], json.dumps([row for row in records[-1]["checks"] if not row["pass"]])[:600], flush=True)
    result = {"format": FORMAT, "evidence": "SYNTHETIC_DEVELOPMENT",
              "meaning": "Scripted by a developer with synthetic data. Not a user study and not a protected test.",
              "environment": {"commit": git("rev-parse", "HEAD"), "uncommittedChanges": bool(git("status", "--porcelain")),
                              "started": iso(started), "seconds": round((now() - started).total_seconds(), 1),
                              "platform": platform.platform(), "cpu": cpu(), "python": platform.python_version(), "clients": 1},
              "summary": summarise(records), "records": records}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"{name}.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    write_csv(args.out / f"{name}.csv", records)
    if name == "results":
        (args.out / "replies.json").write_text(json.dumps(replies, indent=1) + "\n", encoding="utf-8")
    summary = result["summary"]
    print(json.dumps({key: summary[key] for key in summary if key not in ("callMs", "failed")}, indent=1))
    return 1 if summary["failed"] else 0


def cpu():
    try:
        line = next(row for row in Path("/proc/cpuinfo").read_text().splitlines() if row.startswith("model name"))
        return line.split(":", 1)[1].strip()
    except (OSError, StopIteration):
        return platform.processor()


def write_csv(path, records):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["scenario", "group", "feasible", "input", "expected", "actual", "outcome", "basketValidity",
                         "customerMs", "failureCategory", "limitation", "evidence"])
        for row in records:
            failed = [f"{check['check']}: {json.dumps(check['actual'])}" for check in row["checks"] if not check["pass"]]
            writer.writerow([row["scenario"], row["group"], row["feasible"], row["input"], row["expected"],
                             "; ".join(failed) or f"as expected ({len(row['checks'])} checks)", row["outcome"], row["basketValidity"],
                             row["customerMs"], row["failureCategory"] or "", row["limitation"] or "",
                             f"{path.stem}.json#{row['scenario']}"])


if __name__ == "__main__":
    sys.exit(main())
