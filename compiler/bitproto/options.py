"""
bitproto.options
~~~~~~~~~~~~~~~~

Options bitproto supports.
"""

import keyword
import re
from dataclasses import dataclass
from typing import Callable, Optional, Tuple, Union

Value = Union[bool, int, str]
Validator = Callable[..., bool]
OptionDescriptors = Tuple["OptionDescriptor", ...]


def _is_python_module_name(value: str) -> bool:
    """Whether value is a valid dotted python module name (or empty).
    Guards generated import statements against code injection. See issue #88.
    """
    if not value:
        return True
    return all(
        part.isidentifier() and not keyword.iskeyword(part) for part in value.split(".")
    )


_c_identifier_re = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _is_c_name_prefix(value: str) -> bool:
    """Whether value is a valid C identifier (or empty), used as the name
    prefix of generated C definitions. See issue #88.
    """
    return not value or bool(_c_identifier_re.fullmatch(value))


@dataclass(frozen=True)
class OptionDescriptor:
    """Describes an option."""

    name: str
    default: Value
    validator: Optional[Validator] = None
    description: Optional[str] = None


# Message Options
MESSAGE_OPTIONS: OptionDescriptors = (
    OptionDescriptor(
        "max_bytes",
        0,
        lambda v: v >= 0,
        "Setting the maximum limit of number of bytes for target message.",
    ),
)

# Proto Options
PROTO_OPTTIONS: OptionDescriptors = (
    OptionDescriptor(
        "c.struct_packing_alignment",
        0,
        lambda v: 0 <= v <= 8,
        "C language struct packing alignment, defaults to 0",
    ),
    OptionDescriptor(
        "c.name_prefix",
        "",
        _is_c_name_prefix,
        "Name prefix of generated C defintions, defaults to empty.",
    ),
    OptionDescriptor(
        "go.package_path",
        "",
        None,
        "Package path of current golang package, to be imported, e.g.  github.com/path/to/example",
    ),
    OptionDescriptor(
        "py.module_name",
        "",
        _is_python_module_name,
        "Module name of current python module, to be imported, e.g. example_bp",
    ),
)
