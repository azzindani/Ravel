"""A JSON document as the element tree the `xml` extractor reads.

A publisher that serves its text as JSON (GOV.UK's content API, France's open-data portal)
prints the text itself as HTML in one field, with the facts about it in the others. Read as
elements, the same dialect rules name both: `document.embedded_html` reads the text's field,
and `units.attrs` the rest."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any

__all__ = ["JSON_ROOT", "json_element"]

#: The root element's tag: a JSON document names none.
JSON_ROOT = "json"


def json_element(value: Any, tag: str = JSON_ROOT) -> ET.Element:
    """`value` as an element: an object's keys are its children, a list's entries are
    children named `item`, anything else is its text. `null` is an element with no text."""
    element = ET.Element(tag)
    if isinstance(value, dict):
        element.extend(json_element(v, str(k)) for k, v in value.items())
    elif isinstance(value, list):
        element.extend(json_element(v, "item") for v in value)
    elif isinstance(value, bool):
        element.text = "true" if value else "false"
    elif value is not None:
        element.text = str(value)
    return element
