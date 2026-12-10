"""Prerequisite cycle detection (002 T039, R-5, SC-004)."""

from __future__ import annotations

import uuid

import pytest
from app.modules.curriculum.structure import find_cycle_path


def ids(count: int) -> list[uuid.UUID]:
    return [uuid.uuid4() for _ in range(count)]


def test_self_loop_is_a_cycle() -> None:
    (a,) = ids(1)
    assert find_cycle_path([], a, a) == [a, a]


@pytest.mark.parametrize("length", [2, 3, 5])
def test_closing_a_chain_is_refused(length: int) -> None:
    nodes = ids(length)
    # nodes[0] requires nodes[1] requires ... nodes[-1]
    edges = [(nodes[i], nodes[i + 1]) for i in range(length - 1)]
    path = find_cycle_path(edges, nodes[-1], nodes[0])
    assert path is not None
    assert path[0] == nodes[-1] and path[-1] == nodes[-1]
    assert len(path) == length + 1


def test_diamond_dag_is_accepted() -> None:
    a, b, c, d, e = ids(5)
    edges = [(a, b), (a, c), (b, d), (c, d)]
    assert find_cycle_path(edges, e, a) is None
    assert find_cycle_path(edges, a, d) is None  # duplicate path, still acyclic
    assert find_cycle_path(edges, d, e) is None
