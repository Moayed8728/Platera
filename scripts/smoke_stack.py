"""Verify PostgreSQL fixtures and the Java-to-Python readiness hop in local Compose."""
import argparse
import json
import subprocess
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def fetch(origin, endpoint):
    try:
        with urlopen(origin + endpoint, timeout=6) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        with error:
            return error.code, json.load(error)


def wait_for_status(origin, endpoint, status, payload):
    deadline = monotonic() + 90
    while monotonic() < deadline:
        try:
            actual = fetch(origin, endpoint)
            if actual == (status, payload):
                return
        except (OSError, URLError, ValueError) as error:
            actual = error
        sleep(2)
    raise AssertionError(f"Expected {status} {payload} at {endpoint}, received {actual}")


def verify_seed():
    query = (
        "SELECT count(*) FROM listing WHERE id BETWEEN "
        "'50000000-0000-4000-8000-000000000001' AND '50000000-0000-4000-8000-000000000003'; "
        "SELECT count(*) FROM flyway_schema_history WHERE success AND "
        "script IN ('V1__identity_catalog_and_recipe_knowledge.sql', "
        "'R__synthetic_johor_bahru_catalog.sql'); "
        "SELECT count(*) FROM inventory WHERE listing_id BETWEEN "
        "'50000000-0000-4000-8000-000000000001' AND '50000000-0000-4000-8000-000000000003' "
        "AND on_hand >= reserved;"
    )
    result = subprocess.run(
        ["docker", "compose", "exec", "-T", "database", "sh", "-ec",
         'exec psql -X -v ON_ERROR_STOP=1 -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "$1"',
         "--", query],
        check=True, capture_output=True, text=True,
    )
    counts = result.stdout.splitlines()
    if counts != ["3", "2", "3"]:
        raise AssertionError(f"Unexpected listing, migration, or inventory counts: {counts}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8080")
    parser.add_argument("--exercise-failure", action="store_true",
                        help="Stop and restore the local cognitive container.")
    args = parser.parse_args()
    origin = args.origin.rstrip("/")
    wait_for_status(origin, "/api/v1/health", 200, {"status": "up"})
    wait_for_status(origin, "/api/v1/health/ready", 200, {"status": "up"})
    verify_seed()
    if args.exercise_failure:
        try:
            subprocess.run(["docker", "compose", "stop", "ai-service"], check=True)
            wait_for_status(origin, "/api/v1/health/ready", 503, {"status": "down"})
            wait_for_status(origin, "/api/v1/health", 200, {"status": "up"})
        finally:
            subprocess.run(["docker", "compose", "start", "ai-service"], check=True)
        wait_for_status(origin, "/api/v1/health/ready", 200, {"status": "up"})
    print("Java health, PostgreSQL migrations and seed, and Python readiness passed.")
    if args.exercise_failure:
        print("Readiness failed closed during a Python outage and recovered after restart.")


if __name__ == "__main__":
    main()
