import json
from datetime import date, timedelta
from pathlib import Path

import pytest
import requests

from bouncer_engine import check
from bouncer_engine.registries import check_npm, check_pypi
from bouncer_engine.scoring import finding
from bouncer_engine.typosquat import typosquat_of

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def recorded(monkeypatch):
    def get(url, timeout, **kwargs):
        assert 0 < timeout <= 3
        if "api.npmjs.org" in url:
            key = "npm_downloads"
        elif "registry.npmjs.org" in url:
            key = "npm_express"
        elif any(n in url for n in ("reqeusts", "fake-ai-helper-999")):
            key = "pypi_missing"
        else:
            key = "pypi_langchain"
        obj = json.loads((ROOT / f"tests/fixtures/{key}.json").read_text(encoding="utf-8"))
        response = requests.Response()
        response.status_code = obj["status"]
        response._content = json.dumps(obj["body"]).encode()
        return response
    monkeypatch.setattr(requests, "get", get)


def validate(value, schema):
    """Validate the subset of JSON Schema used in the frozen contracts."""
    if "$ref" in schema:
        target = ROOT / "contracts" / schema["$ref"]
        return validate(value, json.loads(target.read_text(encoding="utf-8")))
    types = {"object": dict, "integer": int, "string": str, "null": type(None),
             "boolean": bool, "array": list}
    allowed = schema.get("type", [])
    if isinstance(allowed, str):
        allowed = [allowed]
    assert not allowed or type(value) in [types[t] for t in allowed]
    if "enum" in schema:
        assert value in schema["enum"]
    if isinstance(value, dict):
        assert all(k in value for k in schema.get("required", []))
        for k, sub in schema.get("properties", {}).items():
            if k in value:
                validate(value[k], sub)
    if isinstance(value, list):
        for element in value:
            validate(element, schema["items"])
    if type(value) is int:
        assert schema.get("minimum", value) <= value <= schema.get("maximum", value)


def test_demo(recorded):
    result = check("Is this safe? pip install reqeusts langchain fake-ai-helper-999")
    validate(result, json.loads((ROOT / "contracts/verdict.schema.json").read_text()))
    typo, good, missing = result["findings"]
    assert (typo["verdict"], good["verdict"], missing["verdict"]) == ("BLOCK", "ALLOW", "BLOCK")
    assert typo["reasons"][0]["code"] == "TYPOSQUAT"
    assert typo["suggestion"] == "requests"
    assert missing["reasons"][0]["code"] == "NOT_FOUND"
    assert missing["name"] in result["phantoms"]
    assert result["safe_command"] == "pip install requests langchain"
    assert result["overall"] == "BLOCK" and not result["errors"]


def test_registry_fields(recorded):
    info = check_npm("@org/pkg")
    assert info["exists"] and info["weekly_downloads"] > 0 and info["repo_url"]
    assert info["first_release"] and info["release_count"] and info["latest_version"]
    assert check_pypi("fake-ai-helper-999")["exists"] is False


def test_network_failure(monkeypatch):
    def timeout(*args, **kwargs):
        raise requests.Timeout()
    monkeypatch.setattr(requests, "get", timeout)
    result = check("pip install requests")
    assert result["overall"] == "REVIEW" and result["errors"]
    assert result["safe_command"] is None and not result["phantoms"]
    assert check("npm i express")["overall"] == "REVIEW"
    assert check("pip install reqeusts")["safe_command"] is None


@pytest.mark.parametrize("text", [None, "x" * 20481, "{", '"broken', "", "nothing to check here!"])
def test_bad_input_schema(text):
    validate(check(text), json.loads((ROOT / "contracts/verdict.schema.json").read_text()))


def test_budget_and_limit(recorded):
    assert check("pip install requests", budget_s=0)["overall"] == "REVIEW"
    result = check("pip install " + " ".join(f"fixture-{i}" for i in range(40)))
    assert len(result["findings"]) == 25 and result["truncated"] and not result["safe_command"]


@pytest.mark.parametrize("name, target, method", [
    ("reqeusts", "requests", "edit_distance"), ("expresss", "express", "edit_distance"),
    ("somepkg", "some-pkg", "separator"), ("num0", "numo", "homoglyph"),
    ("node-express", "express", "affix")])
def test_typos(name, target, method):
    assert typosquat_of(name, "npm", [target]) == dict(target=target, method=method, distance=1)
    assert typosquat_of(target, "npm", [target]) is None


def test_scoring(recorded):
    info = check_npm("express")
    info.update(has_install_scripts=True, weekly_downloads=1, deprecated=True, yanked=True,
                first_release=(date.today()-timedelta(days=2)).isoformat(), repo_url=None)
    result = finding(dict(name="express", ecosystem="npm", version=None), info, None)
    assert result["score"] == 100 and result["verdict"] == "BLOCK"
    assert {r["code"]: r["points"] for r in result["reasons"]} == {
        "VERY_NEW": 35, "LOW_DOWNLOADS": 15, "INSTALL_SCRIPTS": 20, "DEPRECATED": 15,
        "YANKED": 15, "NO_REPO": 10}


def test_partial_command(recorded):
    result = check("pip install requests && npm install express")
    assert len(result["findings"]) == 2
    assert not check("pip install requests && other-program")["safe_command"]
    assert not check("pip install requests==2")["safe_command"]
    assert not check('[tool.poetry.dependencies]\nrequests="$(echo bad)"')["safe_command"]
