"""Entrada de compatibilidad para ejecutar sync por nombre de repositorio."""

if __name__ == "__main__":
    import sys

    from scheduling_hub.cli import main

    raise SystemExit(main(["sync", *sys.argv[1:]]))
