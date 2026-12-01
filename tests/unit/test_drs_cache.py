"""
Unit tests for the DRS tree cache file (DRSTree_<user>_<hash>.pkl).

Several "esgdrs make" runs by the same user on different simulations must not share
the cache file, and a cache file being written or removed by another run must never
crash a run.
"""

import getpass
import multiprocessing as mp
import os
import pickle
import tempfile
from types import SimpleNamespace

import pytest

from esgprep._utils import load, store
from esgprep.drs import do_scanning, get_tree_file
from esgprep.drs.constants import CONTROLLED_ARGS
from tests.fixtures.generators import create_files_different_variables
from tests.unit.test_drs_make import get_default_make_args


def make_ctx(**kwargs):
    """Minimal context carrying the attributes read by get_tree_file and do_scanning."""
    ctx = SimpleNamespace(rescan=False, action="upgrade", **{k: None for k in CONTROLLED_ARGS})
    for key, value in kwargs.items():
        setattr(ctx, key, value)
    return ctx


def run_upgrade(incoming_dir, drs_root, tmpdir):
    """Child process: one "esgdrs make upgrade" with its temporary directory set to tmpdir."""
    tempfile.tempdir = tmpdir
    from esgprep.esgdrs import run

    args = get_default_make_args(incoming_dir, drs_root)
    args.copy = False
    args.link = True
    args.max_processes = 2
    run(args)


class TestTreeFile:
    def test_one_file_per_tree(self, tmp_path):
        a = get_tree_file(make_ctx(directory=[str(tmp_path / "sim1")], root=str(tmp_path / "drs")))
        b = get_tree_file(make_ctx(directory=[str(tmp_path / "sim2")], root=str(tmp_path / "drs")))
        c = get_tree_file(make_ctx(directory=[str(tmp_path / "sim1")], root=str(tmp_path / "drs2")))
        assert len({a, b, c}) == 3

    def test_same_tree_same_file(self, tmp_path):
        d1, d2, root = str(tmp_path / "d1"), str(tmp_path / "d2"), str(tmp_path / "drs")
        a = get_tree_file(make_ctx(directory=[d1, d2], root=root, mode="copy"))
        b = get_tree_file(make_ctx(directory=[d2, d1 + "/"], root=root, mode="link"))
        assert a == b

    @pytest.mark.parametrize("error", [OSError, ImportError, KeyError])
    def test_no_user_name(self, monkeypatch, error):
        def getuser():
            raise error("no user name")

        monkeypatch.setattr(getpass, "getuser", getuser)
        path = get_tree_file(make_ctx(directory=["/data/sim"], root="/drs"))
        assert os.path.basename(path).startswith("DRSTree_unknown_")

    def test_in_temporary_directory(self, tmp_path, monkeypatch):
        monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
        path = get_tree_file(make_ctx(directory=["/data/sim"], root="/drs"))
        assert path.startswith(str(tmp_path))


class TestStore:
    def test_store_then_load(self, tmp_path):
        path = tmp_path / "cache.pkl"
        store(str(path), data=[{"a": 1}, [2, 3], None])
        assert list(load(str(path))) == [{"a": 1}, [2, 3], None]
        assert [p.name for p in tmp_path.iterdir()] == ["cache.pkl"]

    def test_store_failure_keeps_previous_file(self, tmp_path):
        path = tmp_path / "cache.pkl"
        store(str(path), data=[{"a": 1}])
        try:
            store(str(path), data=[lambda: None])  # Not picklable.
        except (pickle.PicklingError, AttributeError):
            pass
        assert list(load(str(path))) == [{"a": 1}]
        assert [p.name for p in tmp_path.iterdir()] == ["cache.pkl"]


class TestDoScanning:
    def test_truncated_cache_rescans(self, tmp_path):
        path = tmp_path / "cache.pkl"
        path.write_bytes(pickle.dumps({k: None for k in CONTROLLED_ARGS})[:10])
        assert do_scanning(make_ctx(), str(path)) is True

    def test_empty_cache_rescans(self, tmp_path):
        path = tmp_path / "cache.pkl"
        path.write_bytes(b"")
        assert do_scanning(make_ctx(), str(path)) is True

    def test_cache_from_older_format_rescans(self, tmp_path):
        path = tmp_path / "cache.pkl"
        store(str(path), data=[{"directory": None}])
        assert do_scanning(make_ctx(), str(path)) is True

    def test_same_arguments_reuse(self, tmp_path):
        path = tmp_path / "cache.pkl"
        store(str(path), data=[{k: None for k in CONTROLLED_ARGS}])
        assert do_scanning(make_ctx(), str(path)) is False

    def test_changed_argument_rescans(self, tmp_path):
        path = tmp_path / "cache.pkl"
        store(str(path), data=[{k: None for k in CONTROLLED_ARGS}])
        assert do_scanning(make_ctx(mode="link"), str(path)) is True


class TestParallelRuns:
    def test_two_simulations_in_parallel(self, tmp_path):
        """Two upgrades by the same user, same temporary directory and DRS root, different simulations."""
        drs_root = tmp_path / "drs_root"
        drs_root.mkdir()
        tmpdir = tmp_path / "tmp"
        tmpdir.mkdir()

        expected = 0
        procs = []
        for i in range(2):
            incoming_dir = tmp_path / f"incoming{i}"
            expected += len(create_files_different_variables(incoming_dir, model_id=i, count=5))
            procs.append(
                mp.get_context("spawn").Process(
                    target=run_upgrade, args=(str(incoming_dir), str(drs_root), str(tmpdir))
                )
            )
        for p in procs:
            p.start()
        for p in procs:
            p.join()

        assert [p.exitcode for p in procs] == [0, 0]
        files = [f for f in drs_root.rglob("*.nc") if "/v19810101/" in str(f)]
        assert len(files) == expected
        assert len(list(drs_root.rglob("latest"))) == expected
        # One cache file per simulation, no leftover temporary file.
        assert len(list(tmpdir.glob("DRSTree_*.pkl"))) == 2
        assert list(tmpdir.glob("*.tmp")) == []
