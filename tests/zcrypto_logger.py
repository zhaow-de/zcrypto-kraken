from __future__ import annotations

import contextlib
import logging

from cli.logging.config import _TARGET_LOGGERS


@contextlib.contextmanager
def zcrypto_logger_restored():
    """`cli.logging.config.configure`, which the app's callback runs on every `CliRunner` invoke, gives each logger it
    configures a handler of its own -- stdout without `-l`, the invoke's captured stream, closed when the invoke
    returns -- and turns `propagate` off, and the app undoes neither: a later record then writes to a closed stream, and
    `caplog` never sees it. Put back what the block found, closing what it added. A fixture wider than function scope
    that invokes the app wraps the invoke in this: it runs before the per-test restore takes its snapshot."""
    found = [(logger, list(logger.handlers), logger.level, logger.propagate) for logger in map(logging.getLogger, _TARGET_LOGGERS)]
    try:
        yield
    finally:
        for logger, handlers, level, propagate in found:
            for handler in logger.handlers:
                if handler not in handlers:
                    handler.close()
            logger.handlers[:] = handlers
            logger.setLevel(level)
            logger.propagate = propagate
