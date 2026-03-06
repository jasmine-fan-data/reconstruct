# -*- coding: utf-8 -*-

from decimal import Decimal
from typing import Dict, Tuple

METER_FACTORS: Dict[str, Decimal] = {
    "十元": Decimal("10"),
    "百元": Decimal("100"),
    "千元": Decimal("1000"),
    "万元": Decimal("10000"),
    "十万元": Decimal("100000"),
    "百万元": Decimal("1000000"),
    "千万元": Decimal("10000000"),
    "亿元": Decimal("100000000"),
    "十亿元": Decimal("1000000000"),
    "百亿元": Decimal("10000000000"),
    "千亿元": Decimal("100000000000"),
    "万亿元": Decimal("1000000000000"),
}

ORDERED_AUTO_UNITS = [
    "万亿元",
    "千亿元",
    "百亿元",
    "十亿元",
    "亿元",
    "千万元",
    "百万元",
    "十万元",
    "万元",
    "千元",
    "百元",
    "十元",
]


def _parse_decimal(value: str) -> Decimal:
    """Parse string value into Decimal."""
    text = str(value or "").replace(",", "").strip()
    return Decimal(text)


def _choose_unit(value: Decimal, meter: str) -> Tuple[Decimal, str]:
    """Return scaled value and display unit."""
    if meter != "无" and meter in METER_FACTORS:
        factor = METER_FACTORS[meter]
        return value / factor, meter

    absolute = abs(value)
    for unit in ORDERED_AUTO_UNITS:
        factor = METER_FACTORS[unit]
        if absolute >= factor:
            return value / factor, unit
    return value, ""


def format_unit(index_value: str, meter: str, meter_type: str) -> str:
    """Format metric value with display unit.

    Args:
        index_value: Raw metric value.
        meter: Display granularity.
        meter_type: KPI meter type, supports 元/户数/百分比/无.

    Returns:
        Formatted value string.
    """
    value = _parse_decimal(index_value)

    if meter_type == "百分比":
        percent = value * Decimal("100") if abs(value) <= 1 else value
        return f"{percent:,.2f}%"

    scaled, unit = _choose_unit(value, meter)
    suffix = ""
    if meter_type == "户数":
        suffix = "户"
        if meter == "无":
            unit = ""
            scaled = value

    if meter_type == "无":
        unit = ""

    return f"{scaled:,.2f}{unit}{suffix}"
