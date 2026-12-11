"""Read cell values out of an Excel binary workbook (.xlsb), stdlib only.

Finance keeps the Revenue Forecast as .xlsb. Graph's workbook API and the
Microsoft 365 connector do not read that format reliably, and Orbit cannot
pip install a parser, so this reads the BIFF12 records directly. Values only:
formulas come back as their last saved result, which is what Excel shows.

    from circle import xlsb
    for name, rows in xlsb.read("forecast.xlsb").items():
        for r, cells in rows.items():      # {row: {col: value}}, 0-based
            ...
"""

import struct
import zipfile
import xml.etree.ElementTree as ET

# Cell record types (MS-XLSB 2.3.2)
BLANK, RK, ERROR, BOOL, REAL, ST, ISST = 1, 2, 3, 4, 5, 6, 7
F_STR, F_NUM, F_BOOL, F_ERR = 8, 9, 10, 11
ROW_HDR = 0
SST_ITEM = 19
BUNDLE_SH = 156

ERRORS = {0x00: "#NULL!", 0x07: "#DIV/0!", 0x0F: "#VALUE!", 0x17: "#REF!",
          0x1D: "#NAME?", 0x24: "#NUM!", 0x2A: "#N/A", 0x2B: "#GETTING_DATA"}


def _records(data):
    i, n = 0, len(data)
    while i < n:
        rtype = data[i] & 0x7F
        if data[i] & 0x80:
            i += 1
            rtype |= (data[i] & 0x7F) << 7
        i += 1
        size, shift = 0, 0
        for _ in range(4):
            b = data[i]
            i += 1
            size |= (b & 0x7F) << shift
            shift += 7
            if not b & 0x80:
                break
        yield rtype, data[i:i + size]
        i += size


def _wstr(buf, off):
    """XLWideString at off: (text, next offset)."""
    (count,) = struct.unpack_from("<I", buf, off)
    if count == 0xFFFFFFFF:  # nullable, null
        return None, off + 4
    end = off + 4 + count * 2
    return buf[off + 4:end].decode("utf-16-le", "replace"), end


def _rk(v):
    if v & 2:
        n = v >> 2
        if n & (1 << 29):  # 30-bit signed
            n -= 1 << 30
        x = float(n)
    else:
        (x,) = struct.unpack("<d", struct.pack("<Q", (v & 0xFFFFFFFC) << 32))
    if v & 1:
        x /= 100
    return int(x) if x == int(x) and abs(x) < 1e15 else x


def _sst(z):
    if "xl/sharedStrings.bin" not in z.namelist():
        return []
    out = []
    for t, b in _records(z.read("xl/sharedStrings.bin")):
        if t == SST_ITEM:
            out.append(_wstr(b, 1)[0])
    return out


def sheets(z):
    """[(sheet name, part path)] in workbook order."""
    rels = {}
    root = ET.fromstring(z.read("xl/_rels/workbook.bin.rels"))
    for r in root:
        target = r.get("Target").lstrip("/")
        rels[r.get("Id")] = target if target.startswith("xl/") else "xl/" + target
    out = []
    for t, b in _records(z.read("xl/workbook.bin")):
        if t == BUNDLE_SH:
            rid, off = _wstr(b, 8)
            name, _ = _wstr(b, off)
            if rid in rels:
                out.append((name, rels[rid]))
    return out


def _sheet(data, sst):
    rows, row = {}, None
    for t, b in _records(data):
        if t == ROW_HDR:
            (row,) = struct.unpack_from("<I", b, 0)
            continue
        if t > F_ERR or t == BLANK or row is None:
            continue
        (col,) = struct.unpack_from("<I", b, 0)
        if t == RK:
            v = _rk(struct.unpack_from("<I", b, 8)[0])
        elif t in (REAL, F_NUM):
            (v,) = struct.unpack_from("<d", b, 8)
            if v == int(v) and abs(v) < 1e15:
                v = int(v)
        elif t == ISST:
            i = struct.unpack_from("<I", b, 8)[0]
            v = sst[i] if i < len(sst) else ""
        elif t in (ST, F_STR):
            v = _wstr(b, 8)[0]
        elif t in (BOOL, F_BOOL):
            v = bool(b[8])
        else:  # ERROR, F_ERR
            v = ERRORS.get(b[8], "#ERR")
        if v is None or v == "":
            continue
        rows.setdefault(row, {})[col] = v
    return rows


def read(path, only=None):
    """{sheet name: {row: {col: value}}}. `only` limits to these sheet names."""
    with zipfile.ZipFile(path) as z:
        sst = _sst(z)
        out = {}
        for name, part in sheets(z):
            if only and name not in only:
                continue
            out[name] = _sheet(z.read(part), sst)
        return out


def col_letter(c):
    s = ""
    c += 1
    while c:
        c, r = divmod(c - 1, 26)
        s = chr(65 + r) + s
    return s
