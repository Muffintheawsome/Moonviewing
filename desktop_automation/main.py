"""MacroForge entry point:  python main.py   (see --help for the command-line options)."""
import sys


def _run() -> int:
    if "--test-pad" in sys.argv:                      # the harmless practice window (used by the demo macro)
        sys.argv.remove("--test-pad")
        from macroforge.demo.test_pad import main as pad_main
        return pad_main(sys.argv[1:])
    from macroforge.cli import main
    return main()


if __name__ == "__main__":
    sys.exit(_run())
