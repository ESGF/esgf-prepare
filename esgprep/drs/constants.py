# -*- coding: utf-8 -*-

"""
:platform: Unix
:synopsis: Constants used in this module.

"""

# Spinner description.
SPINNER_DESC = "DRS tree generation"

# Command-line parameter to ignore
CONTROLLED_ARGS = [
    "directory",
    "set_values",
    "set_keys",
    "mode",
    "version",
    "root",
    "no_checksum",
    "checksums_from",
    "upgrade_from_latest",
    "ignore_from_latest",
    "ignore_from_incoming",
]

# Tree context file name, completed with the user name and a hash of the scanned tree.
TREE_FILE_PREFIX = "DRSTree"

# PID prefixes
PID_PREFIXES = {
    "cmip6": "hdl:21.14100",
    "cmip6plus": "hdl:21.14100",
    "primavera": "hdl:21.14100",
    "cordex": "hdl:21.14103",
    "obs4mips": "hdl:21.14102",
    "cmip7": "hdl:21.14107",
}
