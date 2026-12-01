# -*- coding: utf-8 -*-

"""
:platform: Unix
:synopsis: Show mapfile name to be generated..

"""

import re
import traceback
from pathlib import Path

from esgprep.constants import FRAMES
from esgprep.mapfile import build_mapfile_name
from esgprep.mapfile.constants import SPINNER_DESC
from esgprep._utils.print import Print, COLORS, TAGS


class Process(object):
    """
    Child process.

    """

    def __init__(self, ctx):
        """
        Shared processing context between child processes.

        """
        self.mapfile_name = ctx.mapfile_name
        self.outdir = ctx.outdir
        # self.cfg = ctx.cfg
        self.basename = ctx.basename
        self.output_depth = ctx.output_depth
        self.progress = ctx.progress
        self.msg_length = ctx.msg_length
        self.lock = ctx.lock
        self.errors = ctx.errors

    def __call__(self, source):
        """
        Any error switches to the next child process.
        It does not stop the main process at all.

        """
        # Escape in case of error.
        try:
            # Import utilities depending on the source type.
            if isinstance(source, Path):
                from esgprep._utils.path import dataset_id

            else:
                from esgprep._utils.dataset import dataset_id
            # Build dataset identifier.
            # DRS terms are validated during this step.
            reasons = []
            if isinstance(source, Path):
                identifier = dataset_id(source, reasons)
            else:
                identifier = dataset_id(source)

            # Check dataset identifier is not None.
            if not identifier:
                with self.lock:
                    self.errors.value += 1
                    Print.warning(
                        f"Unable to build dataset identifier from DRS path: {source}"
                        + "".join(f" -- {reason}" for reason in reasons)
                    )
                return None

            # Split identifier into name & version.
            # Identifier does not always end by a version.
            dataset = identifier
            version = None

            if re.search(r"\.latest|\.v[0-9]*$", str(identifier)):
                version = identifier.split(".")[-1][
                    1:
                ]  # remove "v" only for name in mapfile NOT for the mapfile name
                dataset = ".".join(identifier.split(".")[:-1])
            # Build mapfile name.
            outfile = build_mapfile_name(self.mapfile_name, dataset, version)
            # Build mapfile directory.
            outdir = Path(self.outdir).resolve(strict=False)
            # Add subdirectories below outdir
            outdir = outdir.joinpath(*dataset.split(".")[: self.output_depth])

            # Build full mapfile path.
            outpath = outdir.joinpath(outfile)

            # Print success.
            msg = "{} <-- {}".format(outfile.with_suffix(""), source)
            with self.lock:
                Print.success(msg)

            # Returns mapfile name or path only.
            if self.basename:
                return outfile
            else:
                return outpath

        except KeyboardInterrupt:
            # Lock error number.
            with self.lock:
                # Increase error counter.
                self.errors.value += 1

            raise

        # Catch known exception with its traceback.
        except Exception:
            # Lock error number.
            with self.lock:
                # Increase error counter.
                self.errors.value += 1

                # Format & print exception traceback.
                exc = traceback.format_exc().splitlines()
                msg = TAGS.SKIP + COLORS.HEADER(str(source)) + "\n"
                msg += "\n".join(exc)
                Print.exception(msg, buffer=True)

            return None

        finally:
            # Lock progress value.
            with self.lock:
                # Increase progress counter.
                self.progress.value += 1

                # Clear previous print.
                msg = "\r{}".format(" " * self.msg_length.value)
                Print.progress(msg)

                # Print progress bar.
                msg = "\r{} {} {}".format(
                    COLORS.OKBLUE(SPINNER_DESC),
                    FRAMES[self.progress.value % len(FRAMES)],
                    source,
                )
                Print.progress(msg)

                # Set new message length.
                self.msg_length.value = len(msg)
