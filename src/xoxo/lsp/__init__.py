"""The language server ``xoxo-lsp`` (ARCHITECTURE.md §21): xoxo's highlighting,
diagnostics and completion for editors, from the scanner, the compiler and the
completion engine. It never builds a session and never runs user code.

This module imports nothing, so ``xoxo.lsp.positions`` and ``xoxo.lsp.tokens`` stay
usable without pygls.
"""
