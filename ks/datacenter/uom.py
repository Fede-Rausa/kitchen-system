"""Unit of measure (UOM) conversion factors and conversion helper for recipes and inventory."""

import polars as pl

DEFAULT_UOM_CONVERSIONS: list[dict] = [
    {"conv_id": 1, "from_uom": "g", "to_uom": "kg", "factor": 0.001},
    {"conv_id": 2, "from_uom": "kg", "to_uom": "g", "factor": 1000.0},
    {"conv_id": 3, "from_uom": "ml", "to_uom": "L", "factor": 0.001},
    {"conv_id": 4, "from_uom": "L", "to_uom": "ml", "factor": 1000.0},
    {"conv_id": 5, "from_uom": "cl", "to_uom": "ml", "factor": 10.0},
    {"conv_id": 6, "from_uom": "ml", "to_uom": "cl", "factor": 0.1},
    {"conv_id": 7, "from_uom": "cl", "to_uom": "L", "factor": 0.01},
    {"conv_id": 8, "from_uom": "L", "to_uom": "cl", "factor": 100.0},
]


def _normalize_uom(uom: str) -> str:
    """Normalize common unit casing (e.g. Kg -> kg, l -> L). In: uom (str). Out: normalized uom (str)."""
    cleaned = uom.strip()
    lower = cleaned.lower()
    if lower == "l":
        return "L"
    if lower in {"g", "kg", "ml", "cl", "pz"}:
        return lower
    return cleaned


def get_default_uom_dataframe() -> pl.DataFrame:
    """Build the default uom_conversions Polars DataFrame. In: none. Out: pl.DataFrame."""
    return pl.DataFrame(
        DEFAULT_UOM_CONVERSIONS,
        schema={"conv_id": pl.Int64, "from_uom": pl.String, "to_uom": pl.String, "factor": pl.Float64},
    )


def convert_uom(
    qty: float,
    from_uom: str,
    to_uom: str,
    conversions_df: pl.DataFrame | None = None,
) -> float:
    """Convert a quantity from one UOM to another using uom_conversions. In: qty (float), from_uom (str), to_uom (str), conversions_df (pl.DataFrame|None). Out: converted qty (float)."""
    src = _normalize_uom(from_uom)
    dst = _normalize_uom(to_uom)
    if src == dst:
        return float(qty)

    df = conversions_df if conversions_df is not None else get_default_uom_dataframe()
    match = df.filter((pl.col("from_uom") == src) & (pl.col("to_uom") == dst))
    if match.is_empty():
        raise ValueError(f"No UOM conversion defined from '{from_uom}' to '{to_uom}'.")
    factor = float(match["factor"].item(0))
    return float(qty) * factor
