"""
Unit tests for esgmapfile error reporting.

- no file found must be an error, not "0 success(es), 0 error(s)";
- a DRS path missing a level must say which DRS term is missing;
- the failed paths file must be written even if --outdir does not exist yet.
"""

import shutil

import pytest

from esgprep._contexts.multiprocessing import FAILED_PATHS_FILENAME
from esgprep.esgdrs import run as drs_run
from esgprep.esgmapfile import run as mapfile_run
from tests.fixtures.generators import create_files_different_variables
from tests.unit.test_mapfile_make import get_default_drs_args, get_default_mapfile_args


def build_drs(drs_test_structure):
    """Build a CMIP6 DRS tree with two datasets and return its root."""
    incoming_dir = drs_test_structure["incoming"]
    drs_root = drs_test_structure["root"]
    create_files_different_variables(incoming_dir, count=2)
    drs_run(get_default_drs_args(incoming_dir, drs_root))
    return drs_root


def drop_activity_level(drs_root):
    """Remove the activity_id level: CMIP6/CMIP/IPSL/... becomes CMIP6/IPSL/..."""
    activity_dir = drs_root / "CMIP6" / "CMIP"
    for child in activity_dir.iterdir():
        shutil.move(str(child), str(drs_root / "CMIP6" / child.name))
    activity_dir.rmdir()


def run_mapfile(args):
    """Run esgmapfile and return its exit code."""
    with pytest.raises(SystemExit) as exc:
        mapfile_run(args)
    return exc.value.code


class TestNoFileFound:
    def test_directory_without_version_is_an_error(self, drs_test_structure, capsys):
        directory = drs_test_structure["tmp_dir"] / "not_a_drs"
        directory.mkdir()
        (directory / "file.nc").write_bytes(b"")
        outdir = drs_test_structure["tmp_dir"] / "mapfiles"

        args = get_default_mapfile_args(directory, outdir)
        assert run_mapfile(args) == 1

        out = capsys.readouterr().out
        assert "No file found" in out
        assert str(directory) in out
        assert "Number of error(s): 1" in out

    def test_missing_version_is_an_error(self, drs_test_structure, capsys):
        drs_root = build_drs(drs_test_structure)
        capsys.readouterr()

        args = get_default_mapfile_args(drs_root, drs_test_structure["tmp_dir"] / "mapfiles")
        args.version = "v20991231"
        assert run_mapfile(args) == 1
        assert "No file found" in capsys.readouterr().out


class TestMissingDRSLevel:
    def test_make_reports_missing_term(self, drs_test_structure, capsys):
        drs_root = build_drs(drs_test_structure)
        drop_activity_level(drs_root)
        capsys.readouterr()

        # --outdir does not exist: every file fails, so no mapfile creates it.
        outdir = drs_test_structure["tmp_dir"] / "not_created" / "mapfiles"
        args = get_default_mapfile_args(drs_root, outdir)
        assert run_mapfile(args) == 2

        out = capsys.readouterr().out
        assert "Unable to build dataset identifier from DRS path" in out
        assert "activity_id" in out
        assert "expected mip_era/activity_id/" in out
        assert "Number of error(s): 2" in out

        # The failed paths file is written into the newly created --outdir.
        failed = (outdir / FAILED_PATHS_FILENAME).read_text().splitlines()
        assert len(failed) == 2

    def test_show_counts_missing_term_as_error(self, drs_test_structure, capsys):
        drs_root = build_drs(drs_test_structure)
        drop_activity_level(drs_root)
        capsys.readouterr()

        args = get_default_mapfile_args(drs_root, drs_test_structure["tmp_dir"] / "mapfiles")
        args.cmd = "show"
        assert run_mapfile(args) == 2

        out = capsys.readouterr().out
        assert "activity_id" in out
        assert "Number of error(s): 2" in out
