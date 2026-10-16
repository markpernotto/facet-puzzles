"""Every outline x fill x style combination builds a valid puzzle with the exact piece count."""
import itertools

import pytest

from facetpuzzles import FILLS, SHAPES, STYLES, build_puzzle
from facetpuzzles.mesh import validate


@pytest.mark.parametrize("shape,fill,outer,inner",
                         list(itertools.product(SHAPES, FILLS, STYLES, STYLES)))
def test_combo(shape, fill, outer, inner):
    pz = build_puzzle(shape, 30, fill, outer, inner, seed=2)
    assert pz.settings["pieces"] == 30
    assert validate(pz) is None


def test_minimum_pieces():
    with pytest.raises(ValueError):
        build_puzzle("square", 9)


def test_deterministic():
    a = build_puzzle("circle", 25, "rings", "jigsaw", "jigsaw", seed=4)
    b = build_puzzle("circle", 25, "rings", "jigsaw", "jigsaw", seed=4)
    assert a.outlines == b.outlines
