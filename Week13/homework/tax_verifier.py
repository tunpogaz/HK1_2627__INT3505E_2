import re

WEIGHTS = (31, 29, 23, 19, 17, 13, 7, 5, 3)
TAX_ID_RE = re.compile(r"^([0-9]{10})(?:-([0-9]{3}))?$")
INVOICE_SERIAL_RE = re.compile(r"^[12][CK][0-9]{2}[A-Z]{3}$")
INVOICE_NUMBER_RE = re.compile(r"^[0-9]{1,8}$")

# Verified leading 2-digit tax authority prefix codes
PROVINCE_CODES = {
    "01": "Ha Noi",
    "02": "Hai Phong",
    "03": "TP. Ho Chi Minh",
    "04": "Da Nang",
}


def verify_payload(payload: object) -> dict:
    """Validate verification input and compute Tax-ID modulo-11 + invoice format status."""
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object.")

    raw_tax_id = payload.get("tax_id")
    if not isinstance(raw_tax_id, str):
        raise ValueError("tax_id must be a 10-digit or 13-digit string.")

    tax_id = raw_tax_id.strip()
    match = TAX_ID_RE.fullmatch(tax_id)
    if not match:
        raise ValueError("tax_id must match NNNNNNNNNN or NNNNNNNNNN-NNN.")

    core, branch = match.group(1), match.group(2)
    if branch == "000":
        raise ValueError("Branch suffix cannot be 000.")

    total = sum(int(d) * w for d, w in zip(core[:9], WEIGHTS))
    expected_check = 10 - (total % 11)
    actual_check = int(core[9])

    if expected_check == 10:
        tax_valid, reason, expected_digit = False, "invalid_reserved_checksum", None
    elif actual_check != expected_check:
        tax_valid, reason, expected_digit = False, "checksum_mismatch", expected_check
    else:
        tax_valid, reason, expected_digit = True, "ok", expected_check

    invoice_serial = payload.get("invoice_serial")
    invoice_number = payload.get("invoice_number")
    amount_vnd = payload.get("amount_vnd")

    invoice_valid = None
    if invoice_serial is not None:
        if not isinstance(invoice_serial, str) or not INVOICE_SERIAL_RE.fullmatch(invoice_serial.strip()):
            raise ValueError("invoice_serial must match Circular 78 format e.g. 1C25TAA.")
        invoice_serial = invoice_serial.strip()
        invoice_valid = True

    if invoice_number is not None:
        if not isinstance(invoice_number, str) or not INVOICE_NUMBER_RE.fullmatch(invoice_number.strip()):
            raise ValueError("invoice_number must be 1 to 8 digits.")
        invoice_number = invoice_number.strip()
        invoice_valid = True if invoice_valid is None else invoice_valid

    if amount_vnd is not None:
        if isinstance(amount_vnd, bool) or not isinstance(amount_vnd, int) or amount_vnd < 0:
            raise ValueError("amount_vnd must be a non-negative integer.")

    province_code = core[:2]
    is_valid = tax_valid and (invoice_valid is not False)
    return {
        "tax_id": tax_id,
        "is_valid": is_valid,
        "status": "valid" if is_valid else "invalid",
        "entity_type": "branch" if branch else "enterprise",
        "province_code": province_code,
        "province_name": PROVINCE_CODES.get(province_code, "Other"),
        "checksum_expected": expected_digit,
        "reason": reason,
        "invoice_serial": invoice_serial,
        "invoice_number": invoice_number,
        "invoice_valid": invoice_valid,
        "amount_vnd": amount_vnd,
    }
