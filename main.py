"""Windows entry point. Import Qt only after file logging is available."""
import logging
import sys
from shanji import __version__
from shanji.diagnostics import configure


def main():
    mode = "smoke" if "--smoke" in sys.argv else "reference" if "--reference" in sys.argv else "desktop"
    directory = configure(mode, "--debug" in sys.argv)
    log = logging.getLogger("shanji")
    log.info("app.start version=%s mode=%s python=%s", __version__, mode, sys.version.split()[0])
    from shanji.app import run
    code = run(mode, directory)
    log.log(logging.ERROR if code else logging.INFO, "app.exit code=%s", code)
    return code


if __name__ == "__main__":
    sys.exit(main())
