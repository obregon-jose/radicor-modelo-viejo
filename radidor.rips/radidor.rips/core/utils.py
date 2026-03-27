"""Utilidades generales del editor."""
import json
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
from typing import Any, Optional
import re

from config.constants import DATE_INPUT_RE


def parse_date_input(s: Optional[str]) -> Optional[str]:
    """Convierte entrada de fecha a formato YYYY-MM-DD."""
    if not s or not isinstance(s, str):
        return None
    m = re.match(DATE_INPUT_RE, s)
    if m:
        d, mth, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            dt = date(y, mth, d)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            return None
    try:
        dt = datetime.strptime(s.strip(), "%Y-%m-%d")
        return dt.strftime("%Y-%m-%d")
    except Exception:
        return None


def calc_age_from_ymd(ymd_str: Optional[str], ref_date: Optional[date] = None) -> Optional[int]:
    """Calcula edad a partir de fecha YYYY-MM-DD."""
    if not ymd_str:
        return None
    try:
        d = datetime.strptime(ymd_str, "%Y-%m-%d").date()
    except Exception:
        return None
    if ref_date is None:
        ref_date = date.today()
    rd = relativedelta(ref_date, d)
    return rd.years


def compact_json_dump(data: Any) -> str:
    """JSON compacto sin espacios."""
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False)


def safe_int(v: Any) -> Optional[int]:
    """Convierte a int de forma segura."""
    try:
        return int(v)
    except Exception:
        return None