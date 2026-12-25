"""Run CLI fixtures independently of machine preferences and filesystem privileges."""

import errno
import os
import subprocess
from unittest import SkipTest


def run_cli(*args, env=None, **options):
    child = dict(os.environ if env is None else env)
    child.pop("AI_PROJECT_SETTINGS", None)
    child["PYTHONUTF8"] = "1"
    if options.get("text"):
        options.setdefault("encoding", "utf-8")
    return subprocess.run(*args, env=child, **options)


def symlink_or_skip(link, target, *, target_is_directory=False):
    try:
        link.symlink_to(target, target_is_directory=target_is_directory)
    except NotImplementedError as error:
        raise SkipTest("symbolic links are unsupported") from error
    except OSError as error:
        if (
            error.errno in (errno.EACCES, errno.EPERM, errno.ENOSYS,
                            getattr(errno, "ENOTSUP", -1), getattr(errno, "EOPNOTSUPP", -1))
            or getattr(error, "winerror", None) in (50, 1314)
        ):
            raise SkipTest("symbolic links are unavailable in this test directory") from error
        raise
