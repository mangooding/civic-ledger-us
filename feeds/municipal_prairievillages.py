"""Officers named in local FY 2026-27 budgets filed with the Nebraska Auditor.

Use only the dated officer columns, never the preparer, address or phone.
Review each packet on rotation. A byte match cannot prove current service.
"""
from .municipal_mayor import _read
from .municipal_platteroll import check_packets


def refresh(previous, day, reader=_read):
    return check_packets(previous, day, reader, 'prairievillages', 16, 22_000_000)
