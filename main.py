"""Windows entry point. Import Qt only after file logging is available."""
import logging
import sys
from time import monotonic
from shanji import __version__
from shanji.diagnostics import configure

# Only the named desktop trial releases opt into startup diagnostics.
DETAILED_LOG_TRIALS = {"0.9.2", "0.10.0", "0.10.1", "0.10.2"}


def _detailed_logging(mode, args):
    if "--no-debug" in args:
        return False
    return "--debug" in args or (mode == "desktop" and __version__ in DETAILED_LOG_TRIALS)


def main():
    started = monotonic()
    mode = "smoke" if "--smoke" in sys.argv else "reference" if "--reference" in sys.argv else "desktop"
    directory = configure(mode, _detailed_logging(mode, sys.argv[1:]))
    log = logging.getLogger("shanji")
    log.info("app.start version=%s mode=%s python=%s debug=%s frozen=%s", __version__, mode,
             sys.version.split()[0], log.isEnabledFor(logging.DEBUG), bool(getattr(sys, "frozen", False)))
    from shanji.app import run
    code = run(mode, directory)
    log.log(logging.ERROR if code else logging.INFO, "app.exit code=%s elapsed_ms=%d",
            code, (monotonic() - started) * 1000)
    return code


if __name__ == "__main__":
    sys.exit(main())
