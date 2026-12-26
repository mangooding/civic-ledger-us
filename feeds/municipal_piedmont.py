"""Western Piedmont council directory, reviewed 2026 edition only.

A delegate is an additional office, never a substitute for a town roster.
Do not transfer a representative to a new name on a changed edition.
"""
from .municipal_canal import check_roll
from .municipal_mayor import _read


def refresh(previous,day,reader=_read):
    return check_roll('piedmont',previous,day,reader)
