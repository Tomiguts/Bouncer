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
    osv = json.loads((ROOT / "tests/fixtures/osv_requests.json").read_text())
    calls = []

    def response(body, status=200):
        reply = requests.Response()
        reply.status_code = status
        reply._content = json.dumps(body).encode()
        return reply

    def post(url, json, timeout):
        assert url == "https://api.osv.dev/v1/querybatch" and 0 < timeout <= 3
        queries = json["queries"]
        calls.append(queries)
        rows = []
        for query in queries:
            assert query["version"]
            if query in osv["queries"]:
                rows.append(osv["results"][osv["queries"].index(query)])
            else:
                rows.append({})
        return response({"results": rows})

    def get(url, timeout, **kwargs):
        assert 0 < timeout <= 3
        if "api.osv.dev" in url:
            return response(osv["details"][url.rsplit("/", 1)[1]])
        if "api.npmjs.org" in url:
            key = "npm_downloads"
        elif "registry.npmjs.org" in url:
            key = "npm_esbuild" if url.endswith("/esbuild") else "npm_express"
        elif any(n in url for n in ("reqeusts", "fake-ai-helper-999")):
            key = "pypi_missing"
        elif "/requests/" in url:
            key = "pypi_requests"
        elif "/docopt/" in url:
            key = "pypi_docopt"
        elif "/numpy/" in url:
            key = "pypi_numpy"
        elif "/pandas/" in url:
            key = "pypi_pandas"
        else:
            key = "pypi_langchain"
        obj = json.loads((ROOT / f"tests/fixtures/{key}.json").read_text(encoding="utf-8"))
        return response(obj["body"], obj["status"])
    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(requests, "post", post)
    return calls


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
    assert result["score"] == 100 and result["verdict"] == "REVIEW"
    assert {r["code"]: r["points"] for r in result["reasons"]} == {
        "VERY_NEW": 35, "LOW_DOWNLOADS": 15, "INSTALL_SCRIPTS": 20, "DEPRECATED": 15,
        "YANKED": 15, "NO_REPO": 10}


def test_partial_command(recorded):
    result = check("pip install requests && npm install express")
    assert len(result["findings"]) == 2
    assert not check("pip install requests && other-program")["safe_command"]
    assert not check("pip install requests==2")["safe_command"]
    assert not check('[tool.poetry.dependencies]\nrequests="$(echo bad)"')["safe_command"]

def test_public_packages_query_only_installable_versions(recorded):
    result = check("pip install requests langchain && npm install express esbuild")
    assert len(recorded) == 1
    assert all(f["verdict"] != "BLOCK" for f in result["findings"])
    assert len(recorded[0]) == 4
    assert all(q.get("version") for q in recorded[0])
    assert recorded[0][0]["version"] == "2.34.2"
    assert "OSV (2.34.2)" in result["findings"][0]["checked"]
    assert not result["errors"]
    scripts = result["findings"][-1]["reasons"]
    assert [r["code"] for r in scripts] == ["INSTALL_SCRIPTS"]


@pytest.mark.parametrize("text", ["requests == 2.31.0  # from requirements.txt",
                                  "requests>=2.30, <2.32", "pip install requests==2.31.0"])
def test_historical_advisories_are_version_specific(recorded, text):
    item = check(text)["findings"][0]
    assert recorded == [[{"package": {"name": "requests", "ecosystem": "PyPI"}, "version": "2.31.0"}]]
    reasons = [r for r in item["reasons"] if r["code"].startswith("VULN_")]
    assert reasons and all("2.31.0" in r["detail"] for r in reasons)
    assert len(reasons) == 3  # OSV returned six IDs, including three aliases.


def test_source_build_hooks_are_unknown(recorded):
    item = check("pip install docopt")["findings"][0]
    assert item["verdict"] == "REVIEW"
    assert any("install hooks" in err for err in item["errors"])
    assert not any(r["code"] == "INSTALL_SCRIPTS" for r in item["reasons"])


@pytest.mark.parametrize("python_version,expected", [
    ((3, 10, 0), ["2.2.6", "2.3.3"]),
    ((3, 12, 0), ["2.5.5", "3.1.2"]),
])
def test_published_wheels_prevent_source_only_warning(recorded, monkeypatch, python_version, expected):
    from bouncer_engine import versions

    monkeypatch.setattr(versions.sys, "version_info", python_version)
    monkeypatch.setattr(versions.sysconfig, "get_platform", lambda: "linux-x86_64")
    result = check("pip install numpy pandas")
    assert result["overall"] == "ALLOW"
    assert [f["verdict"] for f in result["findings"]] == ["ALLOW", "ALLOW"]
    assert [q["version"] for q in recorded[0]] == expected
    assert not result["errors"]


@pytest.mark.parametrize("text", ["git+https://example.test/project.git@main",
                                  "demo @ git+ssh://git@example.test/demo", "pip install git+https://example.test/x"])
def test_git_urls_do_not_become_registry_names(recorded, text):
    result = check(text)
    assert result["overall"] == "REVIEW" and result["errors"]
    assert not recorded and not result["phantoms"] and not result["safe_command"]


def test_unavailable_version_and_missing_name(recorded):
    result = check("pip install requests==99.99.99 fake-ai-helper-999")
    assert [f["verdict"] for f in result["findings"]] == ["REVIEW", "BLOCK"]
    assert result["phantoms"] == ["fake-ai-helper-999"]
    assert not recorded


def test_typos_in_both_ecosystems_verify_substitutions(recorded):
    result = check("pip install reqeusts && npm install expresss")
    assert [f["suggestion"] for f in result["findings"]] == ["requests", "express"]
    assert all(f["verdict"] == "BLOCK" for f in result["findings"])
    assert len(recorded) == 1


@pytest.mark.parametrize("payload", [None, {"results": []}, {"results": [None]},
                                     {"results": [{"next_page_token": "next"}]}])
def test_partial_osv_cannot_allow(recorded, monkeypatch, payload):
    def post(*args, **kwargs):
        if payload is None:
            raise requests.Timeout()
        reply = requests.Response()
        reply.status_code = 200
        reply._content = json.dumps(payload).encode()
        return reply
    monkeypatch.setattr(requests, "post", post)
    result = check("pip install requests")
    assert result["overall"] == "REVIEW" and result["errors"]
    assert not result["safe_command"]


def test_npm_script_and_osv_follow_the_selected_release(monkeypatch, recorded):
    original = requests.get

    def get(url, **kwargs):
        if url == "https://registry.npmjs.org/esbuild":
            reply = original(url, **kwargs)
            body = reply.json()
            body["versions"]["0.1.0"] = {"name": "esbuild", "repository": "https://example.test/source"}
            reply._content = json.dumps(body).encode()
            return reply
        return original(url, **kwargs)

    monkeypatch.setattr(requests, "get", get)
    item = check("npm i esbuild@~0.1.0")["findings"][0]
    assert recorded[0][0]["version"] == "0.1.0"
    assert item["verdict"] == "ALLOW"
    assert "INSTALL_SCRIPTS" not in [r["code"] for r in item["reasons"]]


def test_malicious_advisory_on_pinned_version(recorded, monkeypatch):
    def post(url, json, timeout):
        assert json["queries"][0]["version"] == "2.31.0"
        response = requests.Response()
        response.status_code = 200
        response._content = b'{"results":[{"vulns":[{"id":"MAL-test"}]}]}'
        return response
    monkeypatch.setattr(requests, "post", post)
    result = check("requests==2.31.0")
    assert result["overall"] == "BLOCK" and not result["safe_command"]
    assert result["findings"][0]["reasons"][0]["code"] == "MALICIOUS"


@pytest.mark.parametrize("text", ["pip install --pre requests", "requests==2.31.0\nrequests==2.34.2"])
def test_ambiguous_selection_skips_advisories(recorded, text):
    result = check(text)
    assert not recorded
    assert result["overall"] == "REVIEW"
    assert not result["safe_command"]


@pytest.mark.parametrize("text,name,version", [
    ('@bouncer pip install "requests>=\u2026"', "requests", ">=\u2026"),
    ('pip install "requests=="', "requests", "=="),
    ("requests[security] >= \u2026", "requests", ">=\u2026"),
    ('npm install "@org/server@\u2026"', "@org/server", "\u2026"),
    ('npm install lodash@', "lodash", ""),
])
def test_invalid_version_keeps_package(text, name, version):
    result = check(text)
    item, = result["findings"]
    assert result["overall"] == item["verdict"] == "REVIEW"
    assert (item["name"], item["version"]) == (name, version)
    assert [r["code"] for r in item["reasons"]] == ["UNVERIFIED"]
    assert "version" in item["errors"][0]
    assert result["safe_command"] is None


def test_invalid_version_is_local_to_package(recorded):
    result = check('pip install "requests>=\u2026" langchain')
    assert [item["verdict"] for item in result["findings"]] == ["REVIEW", "ALLOW"]
    assert [q["package"]["name"] for q in recorded[0]] == ["langchain"]


def test_left_pad_downloads_and_osv_unavailable(recorded, monkeypatch):
    def offline(*args, **kwargs):
        raise requests.ConnectionError()
    original_get = requests.get

    def get(url, **kwargs):
        if "api.npmjs.org" in url:
            return offline()
        response = original_get(url, **kwargs)
        body = response.json()
        body["versions"][body["dist-tags"]["latest"]]["deprecated"] = "Deprecated"
        response._content = json.dumps(body).encode()
        return response

    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(requests, "post", offline)
    item, = check("npm install left-pad")["findings"]
    assert (item["verdict"], item["score"]) == ("REVIEW", 40)
    assert sum(r["points"] for r in item["reasons"] if r["code"] == "UNVERIFIED") == 25
    assert len(item["errors"]) == 2


def test_question_checks_both_when_context_is_missing(recorded, monkeypatch):
    original = requests.get
    urls = []

    def get(url, **kwargs):
        urls.append(url)
        if "pypi.org" in url:
            return original("https://pypi.org/pypi/fake-ai-helper-999/json", **kwargs)
        return original(url, **kwargs)

    monkeypatch.setattr(requests, "get", get)
    result = check("check left-pad")
    assert any("pypi.org" in url for url in urls)
    assert any("registry.npmjs.org" in url for url in urls)
    assert result["overall"] != "BLOCK" and not result["phantoms"]
    assert [f["ecosystem"] for f in result["findings"]] == ["npm"]


@pytest.mark.parametrize("text,kind,expected", [
    ("Review my requirements.txt: flask==2.3.2 requests reqeusts numpy>=1.24", "manifest",
     [("flask", "pypi", "==2.3.2"), ("requests", "pypi", None),
      ("reqeusts", "pypi", None), ("numpy", "pypi", ">=1.24")]),
    ("flask==2.3.2\nrequests\nreqeusts\nnumpy>=1.24", "manifest",
     [("flask", "pypi", "==2.3.2"), ("requests", "pypi", None),
      ("reqeusts", "pypi", None), ("numpy", "pypi", ">=1.24")]),
    ('{"dependencies":{"react":"^18.2.0","left-pad":"1.3.0","colourama":"1.0.0"}}', "manifest",
     [("react", "npm", "^18.2.0"), ("left-pad", "npm", "1.3.0"), ("colourama", "npm", "1.0.0")]),
    ('Check my package.json:\n```json\n{"devDependencies":{"@types/node":"^22.0.0"}}\n```', "manifest",
     [("@types/node", "npm", "^22.0.0")]),
    ("import request\nfrom botocore import client\nimport os.path\nfrom sys import argv", "code",
     [("request", "pypi", None), ("botocore", "pypi", None)]),
])
def test_non_command_prompts_produce_findings(recorded, text, kind, expected):
    result = check(text)
    assert result["input_kind"] == kind
    assert result["overall"] in ("ALLOW", "REVIEW", "BLOCK")
    assert [(f["name"], f["ecosystem"], f["version"]) for f in result["findings"]] == expected


@pytest.mark.parametrize("text", [
    "git+https://github.com/example/project.git flask",
    "Review my requirements.txt:\nflask\ngit+https://github.com/example/project.git",
    "pip install git+https://github.com/example/project.git flask",
])
def test_external_source_only_reviews_its_own_finding(recorded, text):
    result = check(text)
    findings = {f["name"]: f for f in result["findings"]}
    assert result["overall"] == "REVIEW"
    assert findings["flask"]["verdict"] == "ALLOW"
    external = findings["git+https://github.com/example/project.git"]
    assert external["verdict"] == "REVIEW"
    assert external["reasons"][0]["detail"] == "Installs from an external source"
    assert [q["package"]["name"] for q in recorded[0]] == ["flask"]
    assert result["safe_command"] == "pip install flask"
