"""Facet Puzzles: generate printable, cuttable and 3D-printable puzzles."""

from .mesh import FILLS, SHAPES, STYLES, Puzzle, build_puzzle

__all__ = ["build_puzzle", "Puzzle", "SHAPES", "FILLS", "STYLES"]
__version__ = "0.1.0"
