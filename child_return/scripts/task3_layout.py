"""Parse the INPUT statement of an NCHS SAS read-in program (treated as text only,
never executed) into {VAR: (start, end)} with 1-based inclusive columns."""
import re

def parse_sas_input(path):
    txt = open(path, encoding="latin-1").read()
    # strip /* */ comments
    txt = re.sub(r"/\*.*?\*/", " ", txt, flags=re.S)
    m = re.search(r"^\s*INPUT\b(.*?);", txt, flags=re.S | re.I | re.M)
    if not m:
        raise ValueError("no INPUT in " + path)
    body = m.group(1)
    out = {}
    for v, s, e in re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s+\$?\s*(\d+)\s*-\s*(\d+)(?:\s+\.\d+)?", body):
        out[v.upper()] = (int(s), int(e))
    return out
