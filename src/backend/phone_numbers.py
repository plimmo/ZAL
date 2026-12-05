from sqlalchemy import and_, case, func, literal


def phone_digits(value: str) -> str:
    return "".join(character for character in value if character in "0123456789")


def normalize_phone_number(value: str) -> str:
    digits = phone_digits(value)
    if len(digits) == 10:
        digits = "7" + digits
    elif len(digits) == 11 and digits.startswith("8"):
        digits = "7" + digits[1:]
    return f"+{digits}"


def normalized_phone_digits_expression(column):
    digits = column
    for separator in ("+", "-", "(", ")", " ", ".", "/", "\t", "\n", "\u00a0"):
        digits = func.replace(digits, separator, "")

    length = func.length(digits)
    first_digit = func.substr(digits, 1, 1)
    return case(
        (
            and_(length == 11, first_digit == "8"),
            literal("7") + func.substr(digits, 2),
        ),
        (length == 10, literal("7") + digits),
        else_=digits,
    )
