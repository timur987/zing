"""Zing customer support assistant."""

__all__ = ["main"]


def main() -> None:
    from zing.cli.main import main as _main

    _main()
