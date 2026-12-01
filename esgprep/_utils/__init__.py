# -*- coding: utf-8 -*-

"""
.. module:: esgprep._utils.__init__.py
   :platform: Unix
   :synopsis: esgprep utilities initializer.

.. moduleauthor:: Guillaume Levavasseur <glipsl@ipsl.fr>

"""

import os
import pickle
import re
import tempfile

from esgprep._utils.print import Print, COLORS, TAGS


def match(pattern, string, inclusive=True):
    """
    Validates a string against a regular expression.
    Only match at the beginning of the string.
    Default is to match inclusive regex.

    """
    if inclusive:
        return True if re.search(pattern, string) else False
    else:
        return True if not re.search(pattern, string) else False


def load(path):
    """
    Loads data from a Pickle file.

    """
    with open(path, "rb") as f:
        while True:
            try:
                yield pickle.load(f)
            except EOFError:
                break


def store(path, data):
    """
    Stores data into a Pickle file.
    Writes a temporary file in the same directory then renames it, so that a reader never sees a partial file.

    """
    fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)), suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            for i in range(len(data)):
                pickle.dump(data[i], f)
        os.replace(tmp_path, path)
    except BaseException:
        os.remove(tmp_path)
        raise


__all__ = ["match", "load", "store", "Print", "COLORS", "TAGS"]
