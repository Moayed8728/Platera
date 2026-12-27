import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import customer_journeys as journeys  # noqa: E402

NOW = datetime(2027, 1, 8, tzinfo=timezone.utc)


def row(name, ingredient, grams, price, stock=6, store="s1", **changes):
    return {**journeys.offer(name, ingredient, grams, price, stock, store), "id": name, "expires": NOW + timedelta(days=2), **changes}


SHOP = [row("chicken", journeys.CHICKEN, 400, "9.00"), row("broccoli", journeys.BROCCOLI, 250, "4.50"),
        row("other", journeys.BROCCOLI, 250, "1.00", store="s2")]


def problems(items, total, offers=SHOP, servings=2, budget="20.00", store="s1"):
    return journeys.basket_problems(offers, journeys.needs_for(servings), budget, store,
                                    [{"listingId": name, "packages": count} for name, count in items], total, NOW)


class IndependentChecks(unittest.TestCase):
    def test_a_correct_basket_has_no_problem(self):
        self.assertEqual([], problems([("chicken", 1), ("broccoli", 1)], "13.50"))

    def test_each_kind_of_wrong_basket_is_named(self):
        pair = [("chicken", 1), ("broccoli", 1)]
        for expected, arguments in {
            "WRONG_TOTAL": (pair, "13.49"), "NOT_ENOUGH_INGREDIENT": ([("chicken", 1)], "9.00"),
            "OTHER_STORE": ([("chicken", 1), ("other", 1)], "10.00"), "STOCK": ([("chicken", 7), ("broccoli", 1)], "67.50"),
            "UNKNOWN_LISTING": ([("nothing", 1)], "1.00"), "DUPLICATE_OR_EMPTY": ([], "0.00"),
        }.items():
            with self.subTest(expected):
                self.assertIn(expected, problems(*arguments))
        self.assertEqual(["OVER_BUDGET"], problems(pair, "13.50", budget="13.49"))
        for change in ({"active": False}, {"expires": NOW}, {"stock": 0}):
            with self.subTest(change):
                self.assertIn("NOT_PURCHASABLE", problems(pair, "13.50", [SHOP[0], {**SHOP[1], **change}]))

    def test_cheapest_uses_whole_packages_from_one_store(self):
        self.assertEqual(1350, journeys.cheapest(SHOP, journeys.needs_for(2), NOW))
        self.assertEqual(2700, journeys.cheapest(SHOP, journeys.needs_for(4), NOW))
        self.assertIsNone(journeys.cheapest(SHOP, journeys.needs_for(40), NOW))

    def test_merchant_fixture_gives_the_hand_calculated_plans(self):
        for name, days, expected in (("baseline", 2, 2420), ("baseline", 3, 2670), ("price_change", 2, 2460)):
            offers = [{**offer, "id": offer["name"], "expires": NOW + timedelta(days=9)} for offer in journeys.merchant_fixture(name)]
            self.assertEqual(expected, journeys.cheapest(offers, journeys.needs_for(2, days), NOW))


class Reporting(unittest.TestCase):
    @staticmethod
    def record(group, feasible, outcome, category=None):
        return {"scenario": "S", "group": group, "feasible": feasible, "outcome": outcome, "failureCategory": category,
                "limitation": None, "customerMs": 5.0, "checks": [], "calls": [], "record": {}}

    def test_refusals_and_infrastructure_are_not_counted_as_product_failures(self):
        summary = journeys.summarise([
            self.record("journey", True, "COMPLETED"), self.record("journey", False, "CORRECT_REJECTION"),
            self.record("journey", True, "FAILED", "INFRASTRUCTURE"), self.record("journey", True, "FAILED", "MARKETPLACE"),
            self.record("language", True, "FAILED", "AI_MODEL")])
        self.assertEqual((1, 2), tuple(summary["completedFeasibleJourneys"][key] for key in ("passed", "total")))
        self.assertEqual((1, 1), tuple(summary["correctRejections"][key] for key in ("passed", "total")))
        self.assertEqual((0, 1), tuple(summary["sharedSentencesUnderstood"][key] for key in ("passed", "total")))
        self.assertEqual(1, summary["infrastructureFailures"])
        self.assertEqual(3, len(summary["failed"]))

    def test_case_names_are_unique(self):
        names = [case["id"] for case in journeys.CASES] + [journeys.EXPIRY["id"]]
        self.assertEqual(len(names), len(set(names)))


if __name__ == "__main__":
    unittest.main()
