"""Decimal-based Discounts and GST calculation engine for CalcMate AI (Stage 4A.3).

All financial calculations use Python's `Decimal` module (28-digit precision)
with `ROUND_HALF_UP` for final currency formatting. Currency symbols (₹, $, €, £)
are display labels only — no currency conversion is performed.
Never uses `eval()`.
"""

import math
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext

from calculator.models import CalculationResult


DECIMAL_PRECISION = 28
CURRENCY_PLACES = Decimal("0.01")
PERCENT_PLACES = Decimal("0.01")
MAX_RATE = Decimal("100")

SUPPORTED_CURRENCIES = {"₹", "$", "€", "£"}
EXAMPLE_GST_RATES = (Decimal("5"), Decimal("12"), Decimal("18"), Decimal("28"))

_TAX_TYPE_ALIASES = {
    "intra_state": "intra_state",
    "intra-state": "intra_state",
    "intrastate": "intra_state",
    "cgst_sgst": "intra_state",
    "inter_state": "inter_state",
    "inter-state": "inter_state",
    "interstate": "inter_state",
    "igst": "inter_state",
}

_VALID_GST_MODES = {"exclusive", "inclusive"}

_HUNDRED = Decimal("100")
_TWO = Decimal("2")
_ZERO = Decimal("0")


def _normalize_zero(value):
    """Turn Decimal('-0') into Decimal('0')."""
    return _ZERO if value == _ZERO else value


def _validate_decimal(value, label="amount"):
    """Validate and convert a numeric input into a finite Decimal.

    Accepts `Decimal` and `int` without touching `float`.
    Accepts finite `float` via `Decimal(str(value))` for caller convenience.
    Strictly rejects booleans, strings, None, NaN, sNaN, and Infinity.
    """
    if isinstance(value, bool):
        raise ValueError(f"Invalid {label}: booleans are not allowed.")

    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError(f"Invalid {label}: NaN and Infinity are not supported.")
        return _normalize_zero(value)

    if isinstance(value, int):
        return _normalize_zero(Decimal(value))

    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"Invalid {label}: NaN and Infinity are not supported.")
        return _normalize_zero(Decimal(str(value)))

    raise ValueError(f"Invalid {label}: expected a numeric value.")


def _validate_non_negative_amount(value, label="amount"):
    """Validate a finite non-negative monetary/numeric amount."""
    amount = _validate_decimal(value, label)
    if amount < _ZERO:
        raise ValueError(f"Invalid {label}: cannot be negative.")
    return amount


def _validate_rate(value, label="rate"):
    """Validate a percentage rate in [0, 100]."""
    rate = _validate_decimal(value, label)
    if rate < _ZERO or rate > MAX_RATE:
        raise ValueError(f"Invalid {label}: must be between 0 and 100.")
    return rate


def _validate_currency(currency):
    """Validate an optional currency display symbol."""
    if currency is None:
        return None
    if not isinstance(currency, str):
        raise ValueError("Currency must be a string symbol such as ₹, $, €, or £.")

    cleaned = currency.strip()
    if not cleaned:
        return None

    if cleaned not in SUPPORTED_CURRENCIES:
        supported = ", ".join(sorted(SUPPORTED_CURRENCIES))
        raise ValueError(
            f"Unsupported currency symbol: '{cleaned}'. Supported symbols: {supported}."
        )
    return cleaned


def _validate_tax_type(tax_type):
    """Normalize and require an explicit GST tax type."""
    if not isinstance(tax_type, str):
        raise ValueError(
            "Tax type is required and must be 'intra_state' (CGST + SGST) "
            "or 'inter_state' (IGST)."
        )
    cleaned = tax_type.strip().lower()
    canonical = _TAX_TYPE_ALIASES.get(cleaned)
    if canonical is None:
        raise ValueError(
            f"Unsupported tax type: '{tax_type}'. "
            "Use 'intra_state' (CGST + SGST) or 'inter_state' (IGST)."
        )
    return canonical


def _validate_gst_mode(mode):
    """Require an explicit GST calculation mode ('exclusive' or 'inclusive')."""
    if not isinstance(mode, str):
        raise ValueError("GST mode is required and must be 'exclusive' or 'inclusive'.")
    cleaned = mode.strip().lower()
    if cleaned not in _VALID_GST_MODES:
        raise ValueError(
            f"Unsupported GST mode: '{mode}'. Use 'exclusive' or 'inclusive'."
        )
    return cleaned


def _round_decimal(value, places=CURRENCY_PLACES):
    """Round a Decimal with ROUND_HALF_UP to the requested quantum."""
    try:
        rounded = value.quantize(places, rounding=ROUND_HALF_UP)
    except InvalidOperation as error:
        if value == value.to_integral_value():
            return _normalize_zero(value)
        raise ValueError(
            "Result is too large to round at the requested precision."
        ) from error
    if rounded == _ZERO:
        return _ZERO.quantize(places)
    return rounded


def _round_currency(value):
    """Round a monetary Decimal to 2 decimal places (ROUND_HALF_UP), keeping 0.00."""
    return _round_decimal(value, CURRENCY_PLACES)


def _format_currency_field(value):
    """Format a rounded currency Decimal string with 2 decimal places (e.g. '0.00')."""
    rounded = _round_currency(value)
    if rounded == _ZERO:
        return "0.00"
    return format(rounded, "f")


def _strip_decimal(value):
    """Format a Decimal without scientific notation or trailing zeros."""
    text = format(_normalize_zero(value), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def _format_percent(value):
    """Format a rate Decimal cleanly (e.g., 18%, 2.5%, 9%)."""
    return f"{_strip_decimal(_round_decimal(value, PERCENT_PLACES))}%"


def _format_amount(value, currency=None):
    """Format a currency or ordinary amount with ROUND_HALF_UP (2 decimal places).

    Whole amounts omit '.00' (e.g., '₹1000'); fractional amounts show 2 decimals
    (e.g., '₹100.50').
    """
    rounded = _round_decimal(value, CURRENCY_PLACES)
    prefix = currency or ""
    sign = "-" if rounded < _ZERO else ""
    magnitude = abs(rounded)

    if magnitude == magnitude.to_integral_value():
        return f"{sign}{prefix}{format(magnitude.to_integral_value(), 'f')}"
    return f"{sign}{prefix}{format(magnitude, 'f')}"


def _to_safe_float(value):
    """Convert Decimal to float for CalculationResult compatibility only."""
    try:
        approx = float(value)
    except OverflowError:
        return None, True

    if not math.isfinite(approx):
        return None, True

    if approx == 0:
        approx = 0.0

    is_approx = Decimal(str(approx)) != value
    return approx, is_approx


def _validate_discount_list(discounts):
    """Validate a non-empty sequence (list/tuple) of discount rates in [0, 100]."""
    if not isinstance(discounts, (list, tuple)) or len(discounts) == 0:
        raise ValueError(
            "Discounts must be a non-empty list or tuple of percentages (0 to 100)."
        )
    return [_validate_rate(rate, "discount percentage") for rate in discounts]


def _resolve_discount_inputs(price, discount_percent=None, discounts=None, currency=None):
    """Validate discount inputs and compute exact single or successive breakdown."""
    original_price = _validate_non_negative_amount(price, "price")
    valid_currency = _validate_currency(currency)

    if discount_percent is not None and discounts is not None:
        raise ValueError(
            "Provide either 'discount_percent' or 'discounts', not both."
        )
    if discount_percent is None and discounts is None:
        raise ValueError(
            "Provide either 'discount_percent' (single) or 'discounts' (successive)."
        )

    if discount_percent is not None:
        rate = _validate_rate(discount_percent, "discount percentage")
        rates = [rate]
        is_successive = False
    else:
        rates = _validate_discount_list(discounts)
        is_successive = len(rates) > 1

    current = original_price
    stages = []
    with localcontext() as ctx:
        ctx.prec = DECIMAL_PRECISION
        for rate in rates:
            stage_discount = _normalize_zero((current * rate) / _HUNDRED)
            price_after = _normalize_zero(current - stage_discount)
            stages.append(
                {
                    "rate": rate,
                    "price_before": current,
                    "discount_amount": stage_discount,
                    "price_after": price_after,
                }
            )
            current = price_after

        final_price = current
        total_discount = _normalize_zero(original_price - final_price)
        if original_price > _ZERO:
            effective_rate = _normalize_zero((total_discount / original_price) * _HUNDRED)
        else:
            effective_rate = _ZERO

    return {
        "original_price": original_price,
        "rates": rates,
        "is_successive": is_successive,
        "stages": stages,
        "total_discount_amount": total_discount,
        "effective_discount_percent": effective_rate,
        "final_price": final_price,
        "currency": valid_currency,
    }


def discount_amount(price, discount_percent):
    """Return the exact Decimal discount amount for a single discount percentage."""
    valid_price = _validate_non_negative_amount(price, "price")
    valid_rate = _validate_rate(discount_percent, "discount percentage")

    with localcontext() as ctx:
        ctx.prec = DECIMAL_PRECISION
        result = (valid_price * valid_rate) / _HUNDRED
    return _normalize_zero(result)


def price_after_discount(price, discount_percent):
    """Return the exact Decimal price remaining after a single discount."""
    valid_price = _validate_non_negative_amount(price, "price")
    off = discount_amount(valid_price, discount_percent)

    with localcontext() as ctx:
        ctx.prec = DECIMAL_PRECISION
        result = valid_price - off
    return _normalize_zero(result)


def successive_discounts(price, discounts):
    """Apply discounts sequentially (not additively) and return final Decimal price."""
    valid_price = _validate_non_negative_amount(price, "price")
    valid_rates = _validate_discount_list(discounts)

    current = valid_price
    with localcontext() as ctx:
        ctx.prec = DECIMAL_PRECISION
        for rate in valid_rates:
            current = current - ((current * rate) / _HUNDRED)
    return _normalize_zero(current)


def build_discount_steps(price, discount_percent=None, discounts=None, currency=None):
    """Build beginner-friendly step-by-step explanations for discount calculations."""
    data = _resolve_discount_inputs(price, discount_percent, discounts, currency)
    cur = data["currency"]
    orig_text = _format_amount(data["original_price"], cur)
    final_text = _format_amount(data["final_price"], cur)
    total_off_text = _format_amount(data["total_discount_amount"], cur)

    if len(data["stages"]) == 1:
        stage = data["stages"][0]
        rate_text = _format_percent(stage["rate"])
        off_text = _format_amount(stage["discount_amount"], cur)
        return [
            "**Step 1:** Identify the operation: **Discount**.",
            f"**Step 2:** Calculate `{rate_text}` of `{orig_text}`: `{off_text}`.",
            f"**Step 3:** Subtract the discount from the original price: `{orig_text} - {off_text} = {final_text}`.",
            f"**Step 4:** Final Price: **{final_text}** (You save **{total_off_text}**).",
        ]

    steps = [
        "**Step 1:** Identify the operation: **Successive Discounts** "
        "(applied one after another, not added together).",
        f"**Step 2:** Start with the original price: `{orig_text}`.",
    ]
    for index, stage in enumerate(data["stages"], start=1):
        rate_text = _format_percent(stage["rate"])
        before_text = _format_amount(stage["price_before"], cur)
        off_text = _format_amount(stage["discount_amount"], cur)
        after_text = _format_amount(stage["price_after"], cur)
        steps.append(
            f"**Step {index + 2}:** Apply discount #{index} (`{rate_text}`) to `{before_text}`: "
            f"`{before_text} - {off_text} = {after_text}`."
        )

    eff_text = _format_percent(data["effective_discount_percent"])
    steps.append(
        f"**Step {len(steps) + 1}:** Total Discount: **{total_off_text}** "
        f"(effective discount: **{eff_text}**)."
    )
    steps.append(f"**Step {len(steps) + 1}:** Final Price: **{final_text}**")
    return steps


def calculate_discount(price, discount_percent=None, discounts=None, currency=None):
    """Calculate single or successive discounts and return CalculationResult."""
    data = _resolve_discount_inputs(price, discount_percent, discounts, currency)
    cur = data["currency"]
    orig_text = _format_amount(data["original_price"], cur)
    final_price = data["final_price"]
    rounded_final = _round_decimal(final_price, CURRENCY_PLACES)
    rounded_discount = _round_decimal(data["total_discount_amount"], CURRENCY_PLACES)
    float_result, is_approx = _to_safe_float(final_price)

    rates_text = ", ".join(_format_percent(rate) for rate in data["rates"])
    if data["is_successive"]:
        expression = f"Successive discounts ({rates_text}) on {orig_text}"
    else:
        expression = f"{rates_text} discount on {orig_text}"

    serialized_stages = [
        {
            "rate": str(stage["rate"]),
            "price_before": str(stage["price_before"]),
            "discount_amount": str(stage["discount_amount"]),
            "price_after": str(stage["price_after"]),
        }
        for stage in data["stages"]
    ]

    details = {
        "operation": "successive_discount" if data["is_successive"] else "discount",
        "result_meaning": "final_price",
        "currency": cur,
        "original_amount": str(data["original_price"]),
        "discount_rates": [str(rate) for rate in data["rates"]],
        "discount_amount": str(data["total_discount_amount"]),
        "rounded_discount_amount": _format_currency_field(rounded_discount),
        "effective_discount_percent": str(data["effective_discount_percent"]),
        "final_amount": str(final_price),
        "exact_result": str(final_price),
        "rounded_result": _format_currency_field(rounded_final),
        "rounding_mode": "ROUND_HALF_UP",
        "result_is_approximate_float": is_approx,
        "precision": "decimal",
        "stages": serialized_stages,
    }

    steps = build_discount_steps(
        price, discount_percent=discount_percent, discounts=discounts, currency=cur
    )

    return CalculationResult(
        kind="discount",
        expression=expression,
        result=float_result,
        formatted_result=_format_amount(final_price, cur),
        steps=steps,
        details=details,
        graph_spec=None,
        source="local",
    )


def calculate_gst_exclusive(amount, gst_rate):
    """Add GST to a GST-exclusive amount and return exact Decimal components."""
    original_amount = _validate_non_negative_amount(amount, "amount")
    rate = _validate_rate(gst_rate, "GST rate")

    with localcontext() as ctx:
        ctx.prec = DECIMAL_PRECISION
        gst_amount = _normalize_zero((original_amount * rate) / _HUNDRED)
        final_amount = _normalize_zero(original_amount + gst_amount)

    return {
        "mode": "exclusive",
        "gst_rate": rate,
        "original_amount": original_amount,
        "taxable_amount": original_amount,
        "gst_amount": gst_amount,
        "final_amount": final_amount,
    }


def calculate_gst_inclusive(amount, gst_rate):
    """Extract GST from a GST-inclusive amount and return exact Decimal components."""
    original_amount = _validate_non_negative_amount(amount, "amount")
    rate = _validate_rate(gst_rate, "GST rate")

    with localcontext() as ctx:
        ctx.prec = DECIMAL_PRECISION
        taxable_amount = _normalize_zero(
            (original_amount * _HUNDRED) / (_HUNDRED + rate)
        )
        gst_amount = _normalize_zero(original_amount - taxable_amount)

    return {
        "mode": "inclusive",
        "gst_rate": rate,
        "original_amount": original_amount,
        "taxable_amount": taxable_amount,
        "gst_amount": gst_amount,
        "final_amount": original_amount,
    }


def calculate_gst_breakdown(amount, gst_rate, tax_type, mode="exclusive"):
    """Calculate GST amounts and split into CGST+SGST (intra-state) or IGST (inter-state).

    `gst_rate` and `tax_type` are required inputs (never assumed silently).
    """
    canonical_tax_type = _validate_tax_type(tax_type)
    canonical_mode = _validate_gst_mode(mode)

    if canonical_mode == "exclusive":
        base = calculate_gst_exclusive(amount, gst_rate)
    else:
        base = calculate_gst_inclusive(amount, gst_rate)

    rate = base["gst_rate"]
    gst_amount = base["gst_amount"]

    with localcontext() as ctx:
        ctx.prec = DECIMAL_PRECISION
        if canonical_tax_type == "intra_state":
            cgst_rate = _normalize_zero(rate / _TWO)
            sgst_rate = _normalize_zero(rate - cgst_rate)
            cgst_amount = _normalize_zero(gst_amount / _TWO)
            sgst_amount = _normalize_zero(gst_amount - cgst_amount)
            igst_rate = _ZERO
            igst_amount = _ZERO
        else:
            cgst_rate = _ZERO
            sgst_rate = _ZERO
            cgst_amount = _ZERO
            sgst_amount = _ZERO
            igst_rate = rate
            igst_amount = gst_amount

    return {
        **base,
        "tax_type": canonical_tax_type,
        "cgst_rate": cgst_rate,
        "cgst_amount": cgst_amount,
        "sgst_rate": sgst_rate,
        "sgst_amount": sgst_amount,
        "igst_rate": igst_rate,
        "igst_amount": igst_amount,
    }


def _rounded_gst_components(breakdown):
    """Round GST components with ROUND_HALF_UP so displayed totals always reconcile.

    - Exclusive mode: round taxable and GST, then set final = taxable + GST.
    - Inclusive mode: round final and taxable, then set GST = final - taxable.
    - Intra-state split: round (rounded_gst / 2) for CGST, then set SGST = GST - CGST.
    """
    zero_currency = Decimal("0.00")

    if breakdown["mode"] == "inclusive":
        rounded_final = _round_currency(breakdown["final_amount"])
        rounded_taxable = _round_currency(breakdown["taxable_amount"])
        rounded_gst = _round_currency(rounded_final - rounded_taxable)
    else:
        rounded_taxable = _round_currency(breakdown["taxable_amount"])
        rounded_gst = _round_currency(breakdown["gst_amount"])
        rounded_final = _round_currency(rounded_taxable + rounded_gst)

    if breakdown["tax_type"] == "intra_state":
        with localcontext() as ctx:
            ctx.prec = DECIMAL_PRECISION
            half_gst = rounded_gst / _TWO
        rounded_cgst = _round_currency(half_gst)
        rounded_sgst = _round_currency(rounded_gst - rounded_cgst)
        rounded_igst = zero_currency
    else:
        rounded_cgst = zero_currency
        rounded_sgst = zero_currency
        rounded_igst = rounded_gst

    return {
        "rounded_taxable_amount": rounded_taxable,
        "rounded_gst_amount": rounded_gst,
        "rounded_final_amount": rounded_final,
        "rounded_cgst_amount": rounded_cgst,
        "rounded_sgst_amount": rounded_sgst,
        "rounded_igst_amount": rounded_igst,
    }


def build_gst_steps(amount, gst_rate, tax_type, mode, currency=None):
    """Build beginner-friendly step-by-step explanations for GST calculations."""
    valid_currency = _validate_currency(currency)
    breakdown = calculate_gst_breakdown(amount, gst_rate, tax_type, mode=mode)
    rounded = _rounded_gst_components(breakdown)

    rate_text = _format_percent(breakdown["gst_rate"])
    orig_text = _format_amount(breakdown["original_amount"], valid_currency)
    taxable_text = _format_amount(rounded["rounded_taxable_amount"], valid_currency)
    gst_text = _format_amount(rounded["rounded_gst_amount"], valid_currency)
    final_text = _format_amount(rounded["rounded_final_amount"], valid_currency)

    tax_label = (
        "Intra-State (CGST + SGST)"
        if breakdown["tax_type"] == "intra_state"
        else "Inter-State (IGST)"
    )

    if breakdown["mode"] == "exclusive":
        steps = [
            f"**Step 1:** Identify the operation: **GST-Exclusive ({tax_label})** at `{rate_text}`.",
            f"**Step 2:** Taxable amount = `{orig_text}`.",
            f"**Step 3:** Calculate GST (`{rate_text}` of `{taxable_text}`): `{gst_text}`.",
        ]
    else:
        steps = [
            f"**Step 1:** Identify the operation: **GST-Inclusive ({tax_label})** at `{rate_text}`.",
            f"**Step 2:** Extract taxable amount: `{orig_text} × 100 ÷ (100 + {_strip_decimal(breakdown['gst_rate'])}) = {taxable_text}`.",
            f"**Step 3:** Extract GST amount: `{orig_text} - {taxable_text} = {gst_text}`.",
        ]

    if breakdown["tax_type"] == "intra_state":
        cgst_text = _format_amount(rounded["rounded_cgst_amount"], valid_currency)
        sgst_text = _format_amount(rounded["rounded_sgst_amount"], valid_currency)
        cgst_rate_text = _format_percent(breakdown["cgst_rate"])
        sgst_rate_text = _format_percent(breakdown["sgst_rate"])
        steps.append(
            f"**Step 4:** Split GST equally: **CGST ({cgst_rate_text}) = {cgst_text}**, "
            f"**SGST ({sgst_rate_text}) = {sgst_text}**."
        )
    else:
        igst_rate_text = _format_percent(breakdown["igst_rate"])
        steps.append(
            f"**Step 4:** Assign full GST to **IGST ({igst_rate_text}) = {gst_text}**."
        )

    if breakdown["mode"] == "exclusive":
        steps.append(
            f"**Step 5:** Final Amount: `{taxable_text} + {gst_text} =` **{final_text}**"
        )
    else:
        steps.append(
            f"**Step 5:** Taxable Amount: **{taxable_text}**, "
            f"Extracted GST: **{gst_text}**, Final Amount: **{final_text}**."
        )

    return steps


def calculate_gst(amount, gst_rate, tax_type, mode, currency=None):
    """Calculate GST with required rate, tax type, and mode; return CalculationResult.

    For `mode="exclusive"`, the headline result is `final_amount`.
    For `mode="inclusive"`, the headline result is the extracted `gst_amount`.
    All four amounts (`original_amount`, `taxable_amount`, `gst_amount`,
    `final_amount`) are always stored as exact Decimal strings in `details`.
    """
    valid_currency = _validate_currency(currency)
    breakdown = calculate_gst_breakdown(amount, gst_rate, tax_type, mode=mode)
    rounded = _rounded_gst_components(breakdown)

    rate_text = _format_percent(breakdown["gst_rate"])
    orig_text = _format_amount(breakdown["original_amount"], valid_currency)

    if breakdown["mode"] == "exclusive":
        headline_exact = breakdown["final_amount"]
        headline_rounded = rounded["rounded_final_amount"]
        result_meaning = "final_amount"
        expression = f"Add {rate_text} GST to {orig_text}"
    else:
        headline_exact = breakdown["gst_amount"]
        headline_rounded = rounded["rounded_gst_amount"]
        result_meaning = "gst_amount"
        expression = f"Extract {rate_text} GST from {orig_text}"

    float_result, is_approx = _to_safe_float(headline_exact)

    details = {
        "operation": f"gst_{breakdown['mode']}",
        "mode": breakdown["mode"],
        "tax_type": breakdown["tax_type"],
        "currency": valid_currency,
        "gst_rate": str(breakdown["gst_rate"]),
        "original_amount": str(breakdown["original_amount"]),
        "taxable_amount": str(breakdown["taxable_amount"]),
        "gst_amount": str(breakdown["gst_amount"]),
        "final_amount": str(breakdown["final_amount"]),
        "cgst_rate": str(breakdown["cgst_rate"]),
        "cgst_amount": str(breakdown["cgst_amount"]),
        "sgst_rate": str(breakdown["sgst_rate"]),
        "sgst_amount": str(breakdown["sgst_amount"]),
        "igst_rate": str(breakdown["igst_rate"]),
        "igst_amount": str(breakdown["igst_amount"]),
        "rounded_taxable_amount": _format_currency_field(rounded["rounded_taxable_amount"]),
        "rounded_gst_amount": _format_currency_field(rounded["rounded_gst_amount"]),
        "rounded_final_amount": _format_currency_field(rounded["rounded_final_amount"]),
        "rounded_cgst_amount": _format_currency_field(rounded["rounded_cgst_amount"]),
        "rounded_sgst_amount": _format_currency_field(rounded["rounded_sgst_amount"]),
        "rounded_igst_amount": _format_currency_field(rounded["rounded_igst_amount"]),
        "result_meaning": result_meaning,
        "exact_result": str(headline_exact),
        "rounded_result": _format_currency_field(headline_rounded),
        "rounding_mode": "ROUND_HALF_UP",
        "result_is_approximate_float": is_approx,
        "precision": "decimal",
    }

    steps = build_gst_steps(
        amount, gst_rate, tax_type, mode=mode, currency=valid_currency
    )

    return CalculationResult(
        kind="gst",
        expression=expression,
        result=float_result,
        formatted_result=_format_amount(headline_rounded, valid_currency),
        steps=steps,
        details=details,
        graph_spec=None,
        source="local",
    )
