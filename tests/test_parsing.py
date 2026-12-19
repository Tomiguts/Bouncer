import sys

import pytest

from bouncer_engine import check
from bouncer_engine.parsers import parse
from bouncer_engine.resolve import resolve


@pytest.mark.parametrize("prefix", ["pip install", "pip3 install", "python -m pip install",
                                    "uv pip install", "uv add", "poetry add", "pipx install"])
def test_python_commands(prefix):
    items, cut = resolve(parse(prefix + " -q Foo_Bar==1.0 foo.bar"))
    assert [(p["name"], p["version"]) for p in items] == [("foo-bar", "==1.0")]
    assert not cut


@pytest.mark.parametrize("prefix", ["npm i", "npm install", "npm add", "pnpm add", "yarn add",
                                    "npx -y", "bunx"])
def test_node_commands(prefix):
    result, _ = resolve(parse(prefix + " @org/pkg@^1.2"))
    assert (result[0]["name"], result[0]["version"]) == ("@org/pkg", "^1.2")


@pytest.mark.parametrize("text, kind, names", [
    ("pip install reqeusts langchain fake-ai-helper-999", "command",
     ["reqeusts", "langchain", "fake-ai-helper-999"]),
    ("import os, cv2, yaml\nfrom PIL import Image", "code", ["opencv-python", "pyyaml", "pillow"]),
    ("import x from 'lodash/fp'\nrequire('node:fs')\nrequire('./local')", "code", ["lodash"]),
    ('{"devDependencies":{"@org/pkg":"^1.2"}}', "manifest", ["@org/pkg"]),
    ('{"mcpServers":{"demo":{"command":"npx","args":["-y","@org/server","--stdio"]}}}',
     "mcp_config", ["@org/server"]),
    ("requests>=2\n# comment\nPillow", "manifest", ["requests", "pillow"]),
    ("https://github.com/example/example", "github_repo", []),
    ("", "unknown", []), ("unrelated prose here!", "unknown", [])])
def test_resolve(text, kind, names):
    parsed = parse(text)
    items, _ = resolve(parsed)
    assert parsed.kind == kind
    assert [p["name"] for p in items] == names


def test_limits_and_errors():
    assert resolve(parse("pip install " + " ".join(f"pkg{i}" for i in range(40))))[1]
    assert check("{")["errors"]
    assert "hunter2" not in str(parse('{"mcpServers":{"a":{"env":{"API_KEY":"hunter2"}}}}'))


@pytest.mark.skipif(sys.version_info < (3, 11), reason="tomllib unavailable")
def test_toml():
    items, _ = resolve(parse('[project]\ndependencies=["requests>=2"]\n'
                             '[tool.poetry.dependencies]\npython="^3.10"\nPillow="*"'))
    assert [p["name"] for p in items] == ["requests", "pillow"]


@pytest.mark.parametrize("text,names", [
    ("Can you check pip install numpy pandas and tell me if it's safe?", ["numpy", "pandas"]),
    ("pip install flask please check it", ["flask"]),
    ('pip install "requests>=2.0" por favor revisa', ["requests"]),
    ("Is this safe to install? npm install left-pad express", ["left-pad", "express"]),
    ("should I install lodash?", ["lodash"]),
    ("check flask, django and reqeusts", ["flask", "django", "reqeusts"]),
    ("I want to install requests", ["requests"]),
    ("is flask safe?", ["flask"]),
])
def test_audit_package_names(text, names):
    items = parse(text).items
    assert [item.name for item in items] == names
    if names == ["lodash"]:
        assert items[0].ecosystem == "npm"


@pytest.mark.parametrize("ending", ["? more", "! more", ". more", ", more", "; more", "\nmore"])
def test_command_ends_at_punctuation(ending):
    assert [p.name for p in parse("pip install flask" + ending).items] == ["flask"]


@pytest.mark.parametrize("text", ["check express and left-pad", "check left-pad and express"])
def test_question_uses_peer_ecosystem(text):
    items = parse(text).items
    assert {p.name for p in items} == {"express", "left-pad"}
    assert all(p.ecosystem == "npm" for p in items)


@pytest.mark.parametrize("text", ["is Django safe?", "is Django ok?", "can I use Django?", "Django safe?"])
def test_known_package_question(text):
    items = parse(text).items
    assert [(p.name, p.ecosystem) for p in items] == [("django", "pypi")]
    assert not parse(text.replace("Django", "fictional-package-987")).items


def test_shared_popularity_entry_uses_npm_context(monkeypatch):
    from bouncer_engine import parsers
    monkeypatch.setattr(parsers, "KNOWN", {"pypi": {"left-pad"}, "npm": {"express", "left-pad"}})
    assert [(p.name, p.ecosystem) for p in parse("check express and left-pad").items] == [
        ("express", "npm"), ("left-pad", "npm")]
