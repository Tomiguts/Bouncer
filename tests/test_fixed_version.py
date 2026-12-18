import json

import pytest
import requests

from bouncer_engine import check
from bouncer_engine.versions import release_order


def reply(data):
    response = requests.Response()
    response.status_code = 200
    response._content = json.dumps(data).encode()
    return response


@pytest.mark.parametrize("eco,name,prefix,expected", [
    ("pypi", "requests", "pip install requests==", 'pip install "requests>=1.10.0"'),
    ("npm", "lodash", "npm install lodash@", "npm install lodash@1.10.0"),
])
@pytest.mark.parametrize("scenario", ["common", "reintroduced", "unfixed", "partial", "malicious",
                                      "other_risk", "unpublished"])
def test_repair_through_public_api(monkeypatch, eco, name, prefix, expected, scenario):
    registry = "PyPI" if eco == "pypi" else "npm"
    versions = ["1.0.0", "1.2.0", "1.10.0", "2.0.0"]
    if scenario == "unpublished":
        versions.remove("1.10.0")
    old = versions[0]
    calls = []

    def get(url, **kwargs):
        if "api.osv.dev" in url:
            aid = url.rsplit("/", 1)[1]
            events = [{"introduced": "0"}, {"fixed": "1.2.0" if aid == "A" else "1.10.0"}]
            if aid == "A" and scenario == "reintroduced":
                events += [{"introduced": "1.9.0"}, {"fixed": "2.0.0"}]
            if aid == "B" and scenario == "unfixed":
                events = [{"introduced": "0"}]
            def affected(pkg, kind, bounds):
                return {"package": {"name": pkg, "ecosystem": registry},
                        "ranges": [{"type": kind, "events": bounds}]}
            return reply({"id": aid, "database_specific": {"severity": "CRITICAL"},
                          "affected": [affected(name, "ECOSYSTEM", events),
                                       affected("different-package", "SEMVER", [{"fixed": "1.1.0"}]),
                                       affected("different-package", "GIT", [{"fixed": "1.0.1"}])]})
        if "api.npmjs.org" in url:
            return reply({"downloads": 10000})
        repo = None if scenario == "other_risk" else "https://example.org/source"
        if eco == "npm":
            return reply({"versions": {v: {"repository": repo} for v in versions},
                          "time": {"created": "2015-01-01"}, "dist-tags": {"latest": versions[-1]}})
        files = [{"filename": "pkg-1-py3-none-any.whl", "packagetype": "bdist_wheel",
                  "upload_time": "2015-01-01"}]
        return reply({"info": {"version": versions[-1], "home_page": repo},
                      "releases": {v: files for v in versions}})

    def post(url, json, timeout):
        queried = [q["version"] for q in json["queries"]]
        calls.append(queried)
        if queried == [old]:
            ids = ["A", "B"]
            if scenario == "malicious":
                ids += ["MAL-test"]
            row = {"vulns": [{"id": aid} for aid in ids]}
            if scenario == "partial":
                row["next_page_token"] = "more"
            return reply({"results": [row]})
        assert all(v in versions and v != old for v in queried)
        return reply({"results": [
            {"vulns": [{"id": "B"}]} if scenario == "unfixed" or v == "1.2.0"
            or (scenario == "reintroduced" and v == "1.10.0") else {} for v in queried]})

    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(requests, "post", post)
    result = check(prefix + old)
    finding = result["findings"][0]
    assert calls[0] == [old]
    if scenario in ("malicious", "unfixed", "partial", "unpublished"):
        assert finding["fixed_version"] is None and result["safe_command"] is None
    else:
        fixed = "2.0.0" if scenario == "reintroduced" else "1.10.0"
        assert finding["fixed_version"] == fixed
        assert finding["verdict"] == "BLOCK"
        command = None if scenario == "other_risk" else expected.replace("1.10.0", fixed)
        assert result["safe_command"] == command


@pytest.mark.parametrize("eco,versions", [
    ("pypi", ["1.0.dev1", "1.0a1", "1.0rc1", "1.0", "1.0.post1", "1!0.1"]),
    ("npm", ["1.0.0-alpha.2", "1.0.0-alpha.10", "1.0.0", "1.0.10"]),
])
def test_fix_version_ordering(eco, versions):
    keys = [release_order(v, eco) for v in versions]
    assert keys == sorted(keys)
    assert release_order('2.0.0" & echo', eco) is None
