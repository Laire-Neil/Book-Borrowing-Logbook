"""Reporting helpers to format and export report data."""
from db import report_currently_borrowed, report_overdue, report_returned, report_all, export_to_csv


def get_currently_borrowed():
    return report_currently_borrowed()


def get_overdue():
    return report_overdue()


def get_returned():
    return report_returned()


def get_all():
    return report_all()


def export(rows, path: str):
    export_to_csv(rows, path)
