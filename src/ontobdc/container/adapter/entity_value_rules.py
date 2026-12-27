import re
from datetime import date
from decimal import Decimal
from typing import ClassVar, List, Pattern

from rdflib.namespace import XSD

from ontobdc.container.domain.model.entity_facade import EntityFacadeField


class EntityValueRules:
    """
    Whether a text is a value a facade field takes: of the datatype of the field (a decimal, a whole number or a date), above
    its ``sh:minExclusive`` and matching its ``sh:pattern``. An empty text is no value, and is not judged here.
    """

    DECIMAL: ClassVar[Pattern[str]] = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)")
    INTEGER: ClassVar[Pattern[str]] = re.compile(r"[+-]?\d+")
    DATE: ClassVar[Pattern[str]] = re.compile(r"\d{4}-\d{2}-\d{2}")
    SEPARATOR: ClassVar[str] = "|"

    @classmethod
    def values(cls, field: EntityFacadeField, text: str) -> List[str]:
        """The values of the text: several, separated by a vertical bar, for a field that holds a list."""
        parts: List[str] = text.split(cls.SEPARATOR) if field.multivalued else [text]

        return [part for part in parts if part.strip()]

    @classmethod
    def check(cls, field: EntityFacadeField, text: str) -> None:
        """
        Raises:
            ValueError: a value of the text is not one the field takes.
        """
        value: str
        for value in cls.values(field, text):
            if field.datatype == str(XSD.decimal) and not cls.DECIMAL.fullmatch(value):
                raise ValueError(f"The field {field.identifier} takes a number, with a point for the decimals, not {value!r}.")
            if field.datatype == str(XSD.integer) and not cls.INTEGER.fullmatch(value):
                raise ValueError(f"The field {field.identifier} takes a whole number, not {value!r}.")
            if field.datatype == str(XSD.date):
                cls._date(field, value)
            if field.minimum_exclusive is not None and not Decimal(value) > Decimal(field.minimum_exclusive):
                raise ValueError(f"The field {field.identifier} takes a number greater than {field.minimum_exclusive}, not {value!r}.")
            if field.pattern is not None and not re.fullmatch(field.pattern, value):
                raise ValueError(f"The field {field.identifier} takes a value that matches {field.pattern}, not {value!r}.")

    @classmethod
    def _date(cls, field: EntityFacadeField, value: str) -> None:
        message: str = f"The field {field.identifier} takes a date as YYYY-MM-DD, not {value!r}."
        if not cls.DATE.fullmatch(value):
            raise ValueError(message)
        try:
            date.fromisoformat(value)
        except ValueError as error:
            raise ValueError(message) from error
