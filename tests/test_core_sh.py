"""tools/core.sh: link the public checkout with the private core repo (two-repo plan, stage 2)."""
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "tools" / "core.sh"


def sh(*a, cwd, env=None, check=True):
    return subprocess.run(list(a), cwd=cwd, env=env, check=check, capture_output=True, text=True)


def git(cwd, *a):
    return sh("git", "-c", "user.name=t", "-c", "user.email=t@t", *a, cwd=cwd).stdout.strip()


@pytest.fixture
def repos(tmp_path):
    # private "core" bare repo with code and results
    seed = tmp_path / "seed"
    seed.mkdir()
    git(seed, "init", "-q", "-b", "main")
    (seed / "algo").mkdir()
    (seed / "algo" / "x.py").write_text("PRIVATE = 1\n")
    (seed / "results").mkdir()
    (seed / "results" / "old.md").write_text("old\n")
    (seed / "results" / "keep.md").write_text("private only\n")
    git(seed, "add", "-A")
    git(seed, "commit", "-qm", "seed")
    bare = tmp_path / "core.git"
    sh("git", "clone", "-q", "--bare", str(seed), str(bare), cwd=tmp_path)
    sh("git", "config", "uploadpack.allowFilter", "true", cwd=bare)
    # public workspace
    ws = tmp_path / "ws"
    ws.mkdir()
    git(ws, "init", "-q", "-b", "main")
    (ws / "algo").mkdir()
    (ws / "algo" / "x.py").write_text("PUBLIC = 1\n")
    (ws / "results").mkdir()
    (ws / "results" / "old.md").write_text("old\n")
    git(ws, "add", "-A")
    git(ws, "commit", "-qm", "ws")
    env = dict(os.environ, CORE_REPO=f"file://{bare}", CORE_DIR=str(tmp_path / "core"), CORE_TOKEN="dummy")
    env.pop("CORE_OVERLAY", None)
    return dict(ws=ws, bare=bare, env=env, tmp=tmp_path)


def core_file(r, path):
    out = sh("git", "--git-dir", str(r["bare"]), "show", f"main:{path}", cwd=r["tmp"], check=False)
    out.stdout = out.stdout.rstrip("\n")
    return out


def test_no_token_keeps_public_code(repos):
    env = dict(repos["env"])
    env.pop("CORE_TOKEN")
    out = sh("bash", str(CORE), "pull", cwd=repos["ws"], env=env)
    assert out.returncode == 0 and "no CORE_TOKEN" in out.stdout
    assert (repos["ws"] / "algo" / "x.py").read_text() == "PUBLIC = 1\n"
    assert "not linked" in sh("bash", str(CORE), "save", cwd=repos["ws"], env=env).stdout


def test_bad_repo_falls_back_and_never_fails(repos):
    env = dict(repos["env"], CORE_REPO="file:///nonexistent/repo.git", CORE_TOKEN="???>>>")   # base64 has a '/'

    out = sh("bash", str(CORE), "pull", cwd=repos["ws"], env=env)
    assert out.returncode == 0 and "clone failed" in out.stdout and "nonexistent" in out.stdout   # reason shown
    assert (repos["ws"] / "algo" / "x.py").read_text() == "PUBLIC = 1\n"


def test_shadow_mode_does_not_overlay(repos):
    out = sh("bash", str(CORE), "pull", cwd=repos["ws"], env=repos["env"])
    assert "shadow mode" in out.stdout
    assert (repos["ws"] / "algo" / "x.py").read_text() == "PUBLIC = 1\n"


def test_overlay_copies_private_dirs(repos):
    env = dict(repos["env"], CORE_OVERLAY="algo")
    out = sh("bash", str(CORE), "pull", cwd=repos["ws"], env=env)
    assert "overlay algo" in out.stdout
    assert (repos["ws"] / "algo" / "x.py").read_text() == "PRIVATE = 1\n"
    assert not (repos["ws"] / "results" / "keep.md").exists()        # results are never overlaid


def test_save_mirrors_changed_results_only(repos):
    ws, env = repos["ws"], repos["env"]
    sh("bash", str(CORE), "pull", cwd=ws, env=env)
    (ws / "results" / "new.md").write_text("new run output\n")          # committed by the public save step
    (ws / "results" / "old.md").write_text("updated\n")
    git(ws, "add", "-A")
    git(ws, "commit", "-qm", "run")
    (ws / "results" / "late.md").write_text("uncommitted\n")            # public commit failed: still mirrored
    (ws / "algo" / "x.py").write_text("PUBLIC = 2\n")                   # code is never saved
    out = sh("bash", str(CORE), "save", "live: test", cwd=ws, env=env)
    assert "saved 3 files" in out.stdout, out.stdout
    assert core_file(repos, "results/new.md").stdout == "new run output"
    assert core_file(repos, "results/old.md").stdout == "updated"
    assert core_file(repos, "results/late.md").stdout == "uncommitted"
    assert core_file(repos, "results/keep.md").stdout == "private only"    # sparse clone deleted nothing
    assert core_file(repos, "algo/x.py").stdout == "PRIVATE = 1"
    msg = sh("git", "--git-dir", str(repos["bare"]), "log", "-1", "--format=%s", "main", cwd=repos["tmp"]).stdout
    assert msg.startswith("live: test")


def test_save_with_nothing_changed(repos):
    sh("bash", str(CORE), "pull", cwd=repos["ws"], env=repos["env"])
    assert "nothing to save" in sh("bash", str(CORE), "save", cwd=repos["ws"], env=repos["env"]).stdout


def test_save_survives_a_concurrent_push(repos):
    ws, env = repos["ws"], repos["env"]
    sh("bash", str(CORE), "pull", cwd=ws, env=env)
    other = repos["tmp"] / "other"                                       # another job pushes first
    sh("git", "clone", "-q", str(repos["bare"]), str(other), cwd=repos["tmp"])
    (other / "results" / "other.md").write_text("from another job\n")
    git(other, "add", "-A")
    git(other, "commit", "-qm", "other")
    sh("git", "push", "-q", "origin", "HEAD:main", cwd=other)
    (ws / "results" / "mine.md").write_text("mine\n")
    out = sh("bash", str(CORE), "save", cwd=ws, env=env)
    assert "saved 1 files" in out.stdout, out.stdout
    assert core_file(repos, "results/other.md").stdout == "from another job"
    assert core_file(repos, "results/mine.md").stdout == "mine"


def test_token_never_in_url_or_output(repos):
    env = dict(repos["env"], CORE_TOKEN="s3cr3t-token-value")
    out = sh("bash", str(CORE), "pull", cwd=repos["ws"], env=env)
    assert "s3cr3t" not in out.stdout + out.stderr
    url = sh("git", "-C", env["CORE_DIR"], "remote", "get-url", "origin", cwd=repos["tmp"]).stdout
    cfg = (Path(env["CORE_DIR"]) / ".git" / "config").read_text()
    assert "s3cr3t" not in url and "extraheader" not in cfg      # one header per call, nothing stored in config
