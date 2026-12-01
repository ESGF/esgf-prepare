"""
Unit tests for "esgdrs make todo --commands-file".

The "todo" action prints the Unix command-lines an upgrade would run. With
--commands-file, these command-lines are also written into the given file, so
that they can be reviewed and run later.
"""

import subprocess

import pytest

from esgprep.esgdrs import run
from tests.fixtures.generators import create_files_different_variables
from tests.unit.test_drs_make import get_default_make_args

COMMANDS = ("mkdir -p ", "cp ", "ln -s ", "ln ", "mv ", "rm -f ")


def todo_args(drs_test_structure, commands_file, **kwargs):
    """Arguments of "esgdrs make todo" on two incoming files."""
    incoming_dir = drs_test_structure["incoming"]
    create_files_different_variables(incoming_dir, count=2)
    args = get_default_make_args(incoming_dir, drs_test_structure["root"])
    args.action = "todo"
    args.commands_file = str(commands_file)
    for key, value in kwargs.items():
        setattr(args, key, value)
    return args


def printed_commands(out):
    """Command-lines printed on stdout."""
    return [line for line in out.splitlines() if line.startswith(COMMANDS)]


class TestCommandsFile:
    @pytest.mark.parametrize("max_processes", [1, 4])
    def test_commands_written(self, drs_test_structure, capsys, max_processes):
        commands_file = drs_test_structure["tmp_dir"] / "commands.sh"
        run(todo_args(drs_test_structure, commands_file, max_processes=max_processes))

        lines = commands_file.read_text().splitlines()
        assert lines, "Commands file is empty"
        assert all(line.startswith(COMMANDS) for line in lines), lines
        # Two files: their version directories, copies and links.
        assert sum(line.startswith("cp ") for line in lines) == 2
        assert sum(line.startswith("ln -s ") for line in lines) == 4

        # The DRS is left untouched ("todo" is a dry-run).
        assert not list(drs_test_structure["root"].rglob("*.nc"))

        if max_processes == 1:
            out = capsys.readouterr().out
            assert printed_commands(out) == lines
            assert f"exported to {commands_file}" in out

    def test_commands_build_the_drs(self, drs_test_structure):
        commands_file = drs_test_structure["tmp_dir"] / "commands.sh"
        run(todo_args(drs_test_structure, commands_file))

        subprocess.run(["bash", "-e", str(commands_file)], check=True)

        drs_root = drs_test_structure["root"]
        files = [f for f in drs_root.rglob("*.nc") if "/v19810101/" in str(f)]
        assert len(files) == 2
        assert all(f.is_file() for f in files)
        assert len(list(drs_root.rglob("latest"))) == 2

    def test_existing_file_without_overwrite(self, drs_test_structure, capsys):
        commands_file = drs_test_structure["tmp_dir"] / "commands.sh"
        commands_file.write_text("previous content\n")

        with pytest.raises(SystemExit) as exc:
            run(todo_args(drs_test_structure, commands_file))

        assert exc.value.code == 1
        assert "--overwrite-commands-file" in capsys.readouterr().out
        assert commands_file.read_text() == "previous content\n"

    def test_existing_file_with_overwrite(self, drs_test_structure):
        commands_file = drs_test_structure["tmp_dir"] / "commands.sh"
        commands_file.write_text("previous content\n")

        run(todo_args(drs_test_structure, commands_file, overwrite_commands_file=True))

        lines = commands_file.read_text().splitlines()
        assert "previous content" not in lines
        assert lines and all(line.startswith(COMMANDS) for line in lines)

    def test_sequential_run_after_parallel_run(self, drs_test_structure):
        """A second run in the same Python process must not use the print buffer of the first run's manager."""
        first = drs_test_structure["tmp_dir"] / "first.sh"
        second = drs_test_structure["tmp_dir"] / "second.sh"
        run(todo_args(drs_test_structure, first, max_processes=2))
        run(todo_args(drs_test_structure, second, max_processes=1))

        # Same commands; the dataset order depends on the scan order.
        assert sorted(first.read_text().splitlines()) == sorted(second.read_text().splitlines())

    @pytest.mark.parametrize("action", ["list", "tree"])
    def test_ignored_without_todo(self, drs_test_structure, capsys, action):
        commands_file = drs_test_structure["tmp_dir"] / "commands.sh"
        run(todo_args(drs_test_structure, commands_file, action=action))

        assert '"--commands-file" argument ignored' in capsys.readouterr().out
        assert not commands_file.exists()
