"""Published terms in Onondaga County and the Lewis County town roll.

The checked public subset excludes addresses, registration IDs and contacts.
Reviewed PDF editions only. A file change requires another roster comparison.
"""
from .municipal_canal import check_roll
from .municipal_mayor import _read


def refresh(previous,day,reader=_read):
    return check_roll('utica',previous,day,reader)
