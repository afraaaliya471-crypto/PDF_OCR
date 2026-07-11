"""Rule-based extraction for common invoice and purchase-order fields."""
import re


def _clean_amount(value: str) -> str:
    match = re.search(r"(?:[A-Z]{3}\s*)?([\d,]+\.\d{2})", value)
    return match.group(1) if match else ""


def _value_after(lines: list[str], *labels: str) -> str:
    """Find a label line and return either its inline value or the following line."""
    for index, line in enumerate(lines):
        for label in labels:
            match = re.match(rf"^{re.escape(label)}(?:\s*\([^)]*\))?\s*:?[ \t]*(.*)$", line, re.IGNORECASE)
            if match:
                inline = match.group(1).strip()
                return inline if inline else (lines[index + 1] if index + 1 < len(lines) else "")
    return ""


def _line_items(lines: list[str]) -> list[dict]:
    try:
        start = next(i for i, line in enumerate(lines) if line.upper() == "LINE TOTAL") + 1
        end = next(i for i in range(start, len(lines)) if lines[i].lower().rstrip(":") == "subtotal")
    except StopIteration:
        return []

    values = lines[start:end]
    items = []
    for index in range(0, len(values) - 3, 4):
        description, quantity, unit_price, amount = values[index:index + 4]
        if re.fullmatch(r"\d+(?:\.\d+)?", quantity) and _clean_amount(unit_price) and _clean_amount(amount):
            items.append({
                "description": description,
                "quantity": quantity,
                "unit_price": _clean_amount(unit_price),
                "amount": _clean_amount(amount),
            })
    return items


def extract_fields(text: str) -> dict:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    upper = text.upper()
    document_type = "Invoice" if re.search(r"(?m)^\s*(?:TAX\s+)?INVOICE\s*$", upper) else "Purchase Order"
    currency = _value_after(lines, "Currency")
    if not re.fullmatch(r"[A-Z]{3}", currency):
        match = re.search(r"\b(AED|USD|EUR|GBP|SAR|QAR|OMR|KWD|BHD)\b", upper)
        currency = match.group(1) if match else ""

    fields = {
        "document_type": document_type,
        "vendor_name": lines[0] if lines else "",
        "invoice_number": _value_after(lines, "Invoice Number", "Invoice No"),
        "po_number": _value_after(lines, "Purchase Order", "PO Number", "PO No"),
        "invoice_date": _value_after(lines, "Invoice Date"),
        "due_date": _value_after(lines, "Due Date"),
        "currency": currency,
        "subtotal": _clean_amount(_value_after(lines, "Subtotal")),
        "tax": _clean_amount(_value_after(lines, "Sales Tax", "VAT", "Tax")),
        "total": _clean_amount(_value_after(lines, "Total Amount Due", "Grand Total", "Amount Due", "Total Amount")),
    }
    return {"fields": fields, "line_items": _line_items(lines)}
