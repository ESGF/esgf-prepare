"""
Unit tests for mapfile make functionality.

Tests the core functionality of creating mapfiles from DRS structures
using the esgmapfile make command.
"""

import re
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

import pytest

from esgprep.esgmapfile import run as mapfile_run
from esgprep.esgdrs import run as drs_run
from esgprep._utils.path import get_project
from tests.fixtures.generators import (
    create_files_different_variables,
)


def get_default_drs_args(incoming_dir, drs_root) -> Namespace:
    """Get default arguments for DRS make command."""
    return Namespace(
        cmd="make",
        log=None,
        debug=False,
        action="upgrade",
        directory=[str(incoming_dir)],
        project="cmip6",
        ignore_dir=re.compile("^.*/(files|\\.[\\w]*).*$"),
        include_file=["^.*\\.nc$"],
        exclude_file=["^\\..*$"],
        color=False,
        no_color=False,
        max_processes=1,
        root=str(drs_root),
        version="v19810101",
        set_value=None,
        set_key=None,
        rescan=True,
        commands_file=None,
        overwrite_commands_file=False,
        upgrade_from_latest=False,
        ignore_from_latest=None,
        ignore_from_incoming=None,
        copy=True,
        link=False,
        symlink=False,
        no_checksum=False,
        checksums_from=None,
        quiet=False,
        prog="esgdrs",
    )


def get_default_mapfile_args(drs_root, outdir) -> Namespace:
    """Get default arguments for mapfile make command."""
    return Namespace(
        cmd="make",
        log=None,
        debug=False,
        directory=[str(drs_root)],
        project="cmip6",
        mapfile="{dataset_id}.v{version}.map",
        outdir=str(outdir),
        all_versions=False,
        version=None,
        latest_symlink=False,
        ignore_dir=re.compile("^.*/(files|\\.[\\w]*).*$"),
        include_file=["^.*\\.nc$"],
        exclude_file=["^\\..*$"],
        max_processes=1,
        color=False,
        no_color=False,
        no_checksum=False,
        checksum_type="sha2-256",
        checksums_from=None,
        tech_notes_url=None,
        tech_notes_title=None,
        no_cleanup=False,
        quiet=False,
        prog="esgmapfile",
    )


class TestMapfileMake:
    """Test class for mapfile make functionality."""

    def test_mapfile_creation_basic(self, drs_test_structure):
        """Test basic mapfile creation from DRS structure."""
        incoming_dir = drs_test_structure["incoming"]
        drs_root = drs_test_structure["root"]
        mapfile_outdir = drs_test_structure["tmp_dir"] / "mapfiles"
        mapfile_outdir.mkdir(parents=True)

        # Step 1: Create DRS structure
        create_files_different_variables(incoming_dir, count=2)
        drs_args = get_default_drs_args(incoming_dir, drs_root)
        drs_run(drs_args)

        # Step 2: Generate mapfiles
        mapfile_args = get_default_mapfile_args(drs_root, mapfile_outdir)
        mapfile_run(mapfile_args)

        # Step 3: Verify mapfiles were created
        mapfiles = list(mapfile_outdir.rglob("*.map"))
        assert len(mapfiles) > 0, "No mapfiles were generated"

        # Step 4: Verify mapfile content
        for mapfile in mapfiles:
            assert mapfile.exists(), f"Mapfile does not exist: {mapfile}"

            with open(mapfile, "r") as f:
                content = f.read()

            # Should contain some data lines (not just comments)
            data_lines = [
                line.strip()
                for line in content.split("\n")
                if line.strip() and not line.startswith("#")
            ]
            assert len(data_lines) > 0, f"Mapfile {mapfile} contains no data entries"

    def test_mapfile_with_multihash(self, drs_test_structure):
        """Test mapfile creation with multihash checksums."""
        incoming_dir = drs_test_structure["incoming"]
        drs_root = drs_test_structure["root"]
        mapfile_outdir = drs_test_structure["tmp_dir"] / "mapfiles"
        mapfile_outdir.mkdir(parents=True)

        # Step 1: Create DRS structure
        create_files_different_variables(incoming_dir, count=1)
        drs_args = get_default_drs_args(incoming_dir, drs_root)
        drs_run(drs_args)

        # Step 2: Generate mapfiles with multihash
        mapfile_args = get_default_mapfile_args(drs_root, mapfile_outdir)
        mapfile_args.checksum_type = "sha2-256"  # Use multihash
        mapfile_run(mapfile_args)

        # Step 3: Verify mapfiles contain multihash checksums
        mapfiles = list(mapfile_outdir.rglob("*.map"))
        assert len(mapfiles) > 0, "No mapfiles were generated"

        for mapfile in mapfiles:
            with open(mapfile, "r") as f:
                content = f.read()

            # Find data lines with checksums
            data_lines = [
                line.strip()
                for line in content.split("\n")
                if line.strip() and not line.startswith("#")
            ]

            assert len(data_lines) > 0, "No data entries found"

            # Verify checksum format in data lines
            for line in data_lines:
                parts = line.split(" | ")
                assert len(parts) >= 3, f"Invalid mapfile entry format: {line}"

                # Find checksum field
                has_checksum = any("checksum=" in part for part in parts)
                assert has_checksum, f"No checksum found in entry: {line}"

                # Verify NO checksum_type is present (since we removed it)
                has_checksum_type = any("checksum_type=" in part for part in parts)
                assert not has_checksum_type, (
                    f"checksum_type should not be present: {line}"
                )

    def test_mapfile_different_checksum_types(self, drs_test_structure):
        """Test mapfile creation with different checksum algorithms."""
        incoming_dir = drs_test_structure["incoming"]
        drs_root = drs_test_structure["root"]
        mapfile_outdir = drs_test_structure["tmp_dir"] / "mapfiles"
        mapfile_outdir.mkdir(parents=True)

        # Create DRS structure once
        create_files_different_variables(incoming_dir, count=1)
        drs_args = get_default_drs_args(incoming_dir, drs_root)
        drs_run(drs_args)

        # Test different checksum algorithms
        algorithms = ["sha2-256", "sha2-512", "sha1"]

        for algo in algorithms:
            algo_outdir = mapfile_outdir / f"test_{algo.replace('-', '_')}"
            algo_outdir.mkdir(parents=True)

            # Generate mapfiles with specific algorithm
            mapfile_args = get_default_mapfile_args(drs_root, algo_outdir)
            mapfile_args.checksum_type = algo
            mapfile_run(mapfile_args)

            # Verify mapfiles were created
            mapfiles = list(algo_outdir.rglob("*.map"))
            assert len(mapfiles) > 0, f"No mapfiles generated for {algo}"

            # Verify content has checksums
            for mapfile in mapfiles:
                with open(mapfile, "r") as f:
                    content = f.read()

                data_lines = [
                    line.strip()
                    for line in content.split("\n")
                    if line.strip() and not line.startswith("#")
                ]

                assert len(data_lines) > 0, f"No data in mapfile for {algo}"

                # Check that all lines have checksums
                for line in data_lines:
                    has_checksum = any(
                        "checksum=" in part for part in line.split(" | ")
                    )
                    assert has_checksum, f"Missing checksum in {algo} mapfile: {line}"

    def test_mapfile_empty_drs(self, drs_test_structure):
        """Test mapfile creation behavior with empty DRS structure."""
        drs_root = drs_test_structure["root"]
        mapfile_outdir = drs_test_structure["tmp_dir"] / "mapfiles"
        mapfile_outdir.mkdir(parents=True)

        # Try to generate mapfiles from empty DRS: no file found is an error
        mapfile_args = get_default_mapfile_args(drs_root, mapfile_outdir)
        with pytest.raises(SystemExit) as exc:
            mapfile_run(mapfile_args)
        assert exc.value.code == 1

        # Should not create any mapfiles or should create empty ones
        mapfiles = list(mapfile_outdir.rglob("*.map"))
        # Either no mapfiles created, or they're empty
        if mapfiles:
            for mapfile in mapfiles:
                with open(mapfile, "r") as f:
                    content = f.read()
                data_lines = [
                    line.strip()
                    for line in content.split("\n")
                    if line.strip() and not line.startswith("#")
                ]
                assert len(data_lines) == 0, (
                    f"Unexpected data in mapfile from empty DRS: {mapfile}"
                )

    def test_mapfile_dataset_names(self, drs_test_structure):
        """Test that mapfile names follow correct dataset naming convention."""
        incoming_dir = drs_test_structure["incoming"]
        drs_root = drs_test_structure["root"]
        mapfile_outdir = drs_test_structure["tmp_dir"] / "mapfiles"
        mapfile_outdir.mkdir(parents=True)

        # Create DRS structure
        create_files_different_variables(incoming_dir, count=2)
        drs_args = get_default_drs_args(incoming_dir, drs_root)
        drs_run(drs_args)

        # Generate mapfiles
        mapfile_args = get_default_mapfile_args(drs_root, mapfile_outdir)
        mapfile_run(mapfile_args)

        # Verify mapfile naming convention
        mapfiles = list(mapfile_outdir.rglob("*.map"))
        assert len(mapfiles) > 0, "No mapfiles were generated"

        for mapfile in mapfiles:
            # Mapfile names should follow CMIP6 dataset naming convention
            filename = mapfile.name
            assert filename.endswith(".map"), (
                f"Mapfile should end with .map: {filename}"
            )

            # Should contain project and other DRS elements
            assert "CMIP6" in filename, f"Mapfile name should contain CMIP6: {filename}"

    def test_mapfile_failed_dataset_id_counts_as_error(self, drs_test_structure, capfd):
        """Test that files failing dataset_id extraction are counted as errors, not silently skipped."""
        incoming_dir = drs_test_structure["incoming"]
        drs_root = drs_test_structure["root"]
        mapfile_outdir = drs_test_structure["tmp_dir"] / "mapfiles"
        mapfile_outdir.mkdir(parents=True)

        # Step 1: Create DRS structure with valid files
        create_files_different_variables(incoming_dir, count=1)
        drs_args = get_default_drs_args(incoming_dir, drs_root)
        drs_run(drs_args)

        # Step 2: Run mapfile generation but with dataset_id always returning None
        mapfile_args = get_default_mapfile_args(drs_root, mapfile_outdir)

        with patch("esgprep._utils.path.dataset_id", return_value=None):
            with pytest.raises(SystemExit) as exc_info:
                mapfile_run(mapfile_args)

        # Should exit with a non-zero code (error count)
        assert exc_info.value.code > 0, (
            "Expected non-zero exit code when dataset_id fails, "
            "got 0 (the old 'silent skip' bug)"
        )

        # Verify warning message was printed
        captured = capfd.readouterr()
        output = captured.out + captured.err
        assert "Unable to build dataset identifier" in output

        # No mapfiles should have been created
        mapfiles = list(mapfile_outdir.rglob("*.map"))
        assert len(mapfiles) == 0, "No mapfiles should be generated when dataset_id fails"


class TestGetProject:
    """Tests for the get_project function's error reporting."""

    def test_get_project_no_databases(self, capfd):
        """Test that get_project reports a clear error when no vocabulary databases are installed."""
        path = Path("/mnt/data/CORDEX-CMIP6/DD/EUR-12/file.nc")

        with patch("esgprep._utils.path.ev.get_all_projects", return_value=[]):
            result = get_project(path)

        assert result is None

        captured = capfd.readouterr()
        output = captured.out + captured.err
        assert "No esgvoc vocabulary databases found" in output
        assert "esgvoc use" in output

    def test_get_project_no_match_returns_none(self):
        """Test that get_project returns None when no project matches the path.

        No warning is emitted — the message is debug-level because callers
        (e.g. DRSPathCollector) handle None gracefully and may find the
        project deeper in the directory tree.
        """
        path = Path("/mnt/data/CORDEX-CMIP6/DD/EUR-12/file.nc")

        # Simulate having cmip6 and cmip7 installed but NOT cordex-cmip6
        with patch("esgprep._utils.path.ev.get_all_projects", return_value=["cmip6", "cmip7"]):
            result = get_project(path)

        assert result is None

    def test_get_project_match_logs_db_version(self, capfd):
        """Test that get_project logs the vocabulary DB version when a project is found."""
        path = Path("/mnt/data/cmip6/CMIP/IPSL/file.nc")

        db_info = {"version": "v2.1.0", "source": "registry", "path": "/home/user/.esgvoc/cmip6/v2.1.0.db"}

        with patch("esgprep._utils.path.ev.get_all_projects", return_value=["cmip6"]):
            with patch("esgprep._utils.path.ev.get_active_database_info", return_value=db_info):
                # Enable debug mode to capture debug output
                from esgprep._utils.print import Print
                old_debug = Print.DEBUG
                Print.DEBUG = True
                try:
                    result = get_project(path)
                finally:
                    Print.DEBUG = old_debug

        assert result == "cmip6"

        captured = capfd.readouterr()
        output = captured.out + captured.err
        assert "v2.1.0" in output
        assert "registry" in output

    def test_get_project_multiple_matches(self, capfd):
        """Test that get_project warns when multiple projects match the path."""
        # A path that contains both 'cmip6' and 'cmip7' as parts
        path = Path("/mnt/data/cmip6/cmip7/file.nc")

        with patch("esgprep._utils.path.ev.get_all_projects", return_value=["cmip6", "cmip7"]):
            result = get_project(path)

        assert result is None

        captured = capfd.readouterr()
        output = captured.out + captured.err
        assert "Multiple project codes found" in output


def _dataset_facets(mapfile: Path) -> list[str]:
    """Return the dataset identifier facets of a mapfile name, without the version."""
    facets = mapfile.name.removesuffix(".map").split(".")
    if re.fullmatch(r"v[0-9]+|latest|v\{version\}", facets[-1]):
        facets = facets[:-1]
    return facets


class TestMapfileOutputDepth:
    """Tests for the --output-depth option of esgmapfile make/show."""

    def _make(self, drs_test_structure, depth=None, count=2):
        """Build a DRS tree, run esgmapfile make and return (outdir, mapfiles)."""
        incoming_dir = drs_test_structure["incoming"]
        drs_root = drs_test_structure["root"]
        outdir = drs_test_structure["tmp_dir"] / "mapfiles"
        outdir.mkdir(parents=True)

        create_files_different_variables(incoming_dir, count=count)
        drs_run(get_default_drs_args(incoming_dir, drs_root))

        mapfile_args = get_default_mapfile_args(drs_root, outdir)
        if depth is not None:
            mapfile_args.output_depth = depth
        mapfile_run(mapfile_args)

        mapfiles = list(outdir.rglob("*.map"))
        assert len(mapfiles) == count, f"Expected {count} mapfiles, got {mapfiles}"
        return outdir, mapfiles

    def test_output_depth_missing_is_flat(self, drs_test_structure):
        """Without output_depth (e.g. Python callers), mapfiles stay in outdir."""
        outdir, mapfiles = self._make(drs_test_structure)

        for mapfile in mapfiles:
            assert mapfile.parent == outdir.resolve(), (
                f"Mapfile should be directly in outdir: {mapfile}"
            )

    def test_output_depth_zero_is_flat(self, drs_test_structure):
        """--output-depth 0 keeps all mapfiles directly in outdir."""
        outdir, mapfiles = self._make(drs_test_structure, depth=0)

        for mapfile in mapfiles:
            assert mapfile.parent == outdir.resolve(), (
                f"Mapfile should be directly in outdir: {mapfile}"
            )

    def test_output_depth_creates_leading_facet_dirs(self, drs_test_structure):
        """--output-depth N nests mapfiles under the first N dataset facets."""
        outdir, mapfiles = self._make(drs_test_structure, depth=3)

        for mapfile in mapfiles:
            subdirs = mapfile.parent.relative_to(outdir.resolve()).parts
            assert list(subdirs) == _dataset_facets(mapfile)[:3], (
                f"Unexpected subdirectories for {mapfile.name}: {subdirs}"
            )

    def test_output_depth_larger_than_facet_count(self, drs_test_structure):
        """A depth above the facet count nests all facets, without version or working extension."""
        outdir, mapfiles = self._make(drs_test_structure, depth=99)

        for mapfile in mapfiles:
            subdirs = mapfile.parent.relative_to(outdir.resolve()).parts
            assert list(subdirs) == _dataset_facets(mapfile), (
                f"Unexpected subdirectories for {mapfile.name}: {subdirs}"
            )
            assert "part" not in subdirs

        # Working files must all have been renamed.
        assert not list(outdir.rglob("*.part")), "Working .part files left behind"

    def test_show_matches_make_directories(self, drs_test_structure, capfd):
        """esgmapfile show reports the same subdirectories as make writes."""
        outdir, mapfiles = self._make(drs_test_structure, depth=3)
        capfd.readouterr()

        show_args = get_default_mapfile_args(drs_test_structure["root"], outdir)
        show_args.cmd = "show"
        show_args.output_depth = 3
        mapfile_run(show_args)

        output = capfd.readouterr().out
        shown = [
            Path(line.strip())
            for line in output.splitlines()
            if line.strip().endswith(".map")
        ]
        assert len(shown) == len(mapfiles), f"Unexpected show output: {output}"
        assert {p.parent for p in shown} == {m.parent for m in mapfiles}

    def test_non_negative_int(self):
        """--output-depth accepts integers >= 0 only."""
        import argparse

        from esgprep.esgmapfile import non_negative_int

        assert non_negative_int("0") == 0
        assert non_negative_int("5") == 5
        with pytest.raises(argparse.ArgumentTypeError):
            non_negative_int("-1")
        with pytest.raises(ValueError):
            non_negative_int("abc")
