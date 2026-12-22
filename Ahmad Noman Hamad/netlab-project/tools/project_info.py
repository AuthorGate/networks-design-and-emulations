#!/usr/bin/env python3
"""Sh!Va Network Automation Lab - official academic information loader.

Ahmad Noman Hamad - Network and Information Security,
An-Najah National University. Supervisor: Dr. Jehad Hamamreh.

Reads ../project-info.conf (shell KEY="value" pairs) so every generator uses
the same student name, ID, major, university, supervisor and file names.
Usage: from project_info import INFO; INFO["STUDENT_NAME"]
"""
import os
import re

CONF = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "project-info.conf")
REQUIRED = ("STUDENT_NAME", "MAJOR", "UNIVERSITY", "SUPERVISOR", "PROJECT_TITLE",
            "PROJECT_SUBTITLE", "PROJECT_BRANDING")


def load(path=CONF):
    info = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            m = re.match(r'^([A-Z_]+)="(.*)"\s*$', line)
            if m:
                info[m.group(1)] = m.group(2)
    missing = [k for k in REQUIRED if not info.get(k)]
    if missing:
        raise SystemExit(f"project-info.conf: missing {', '.join(missing)}")
    return info


INFO = load()

if __name__ == "__main__":
    for k in REQUIRED:
        print(f"{k}={INFO[k]}")
