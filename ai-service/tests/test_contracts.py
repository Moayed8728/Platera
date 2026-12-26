from pathlib import Path

import pytest
from openapi_spec_validator import validate
from openapi_spec_validator.readers import read_from_filename

from app.main import create_app


CONTRACTS = Path(__file__).resolve().parents[2] / "docs" / "contracts"


@pytest.mark.parametrize("contract", sorted(CONTRACTS.glob("*.openapi.yaml")), ids=lambda path: path.name)
def test_checked_in_openapi_contract(contract):
    spec, base_uri = read_from_filename(str(contract))
    validate(spec, base_uri=base_uri)


def test_implemented_python_operations_match_contract(monkeypatch):
    monkeypatch.setenv("COGNITIVE_SERVICE_TOKEN", "test-token-only-for-health-checks")
    spec, _ = read_from_filename(str(CONTRACTS / "cognitive.openapi.yaml"))
    live = create_app().openapi()["paths"]
    assert live.keys() == spec["paths"].keys()
    for path, operations in spec["paths"].items():
        if "$ref" in operations:
            linked, fragment = operations["$ref"].split("#/paths/", 1)
            linked_spec, _ = read_from_filename(str(CONTRACTS / linked))
            operations = linked_spec["paths"][fragment.replace("~1", "/").replace("~0", "~")]
        assert live[path].keys() == operations.keys()
        for method, operation in operations.items():
            assert operation["responses"].keys() <= live[path][method]["responses"].keys()
