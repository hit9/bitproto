import ast

import pytest

from bitproto._ast import Constant, IntegerConstant, Alias, Enum, EnumField, Message
from bitproto.errors import InvalidOptionValue
from bitproto.renderer.formatter import CaseStyleMapping
from bitproto.parser import parse_string
from bitproto.renderer.impls import renderer_registry
from bitproto.renderer.impls.c.formatter import CFormatter
from bitproto.renderer.impls.go.formatter import GoFormatter
from bitproto.renderer.impls.py.formatter import PyFormatter


def test_case_style_mapping():
    d = CaseStyleMapping(
        {
            Constant: "upper",
            Alias: "pascal",
            Enum: "pascal",
            EnumField: ("snake", "upper"),
            Message: "pascal",
        }
    )

    assert d[Constant] == "upper"
    assert d[IntegerConstant] == "upper"
    assert d[Message] == "pascal"


def test_issue_70():
    proto_string = """
    proto example
    option c.name_prefix = "lowercase"
    const my_const = 42;
    """
    proto = parse_string(proto_string)

    for lang, expect in [
        ("c", "LOWERCASEMY_CONST"),
        ("go", "MY_CONST"),  # before this fix: my_const
        ("py", "MY_CONST"),  # before this fix: my_const
    ]:
        render_class_s = renderer_registry[lang]

        found = False
        for render_class in render_class_s:
            renderer = render_class(proto)
            out_string = renderer.render_string()
            if expect in out_string:
                found = True
                break

        assert found


# Regression tests for issue #88: string values from .bitproto sources must
# be escaped when rendered into target language code, so that they cannot
# terminate the string literal and inject code.

ISSUE_88_POC_PROTO = r"""
proto example
const FIRMWARE = "v1\"; INJECTED = True; _ = \"";
"""

ISSUE_88_POC_VALUE = 'v1"; INJECTED = True; _ = "'


@pytest.mark.parametrize(
    "value",
    [
        ISSUE_88_POC_VALUE,
        'a\\b"c\nd\te中文',
        '"""',
        "'",
        "\x00\x1f\x7f",
        "",
    ],
)
def test_issue_88_py_format_str_value(value):
    literal = PyFormatter().format_str_value(value)
    assert ast.literal_eval(literal) == value


def test_issue_88_py_string_constant_injection():
    proto = parse_string(ISSUE_88_POC_PROTO)
    out_string = renderer_registry["py"][0](proto).render_string()

    namespace = {}
    exec(compile(out_string, "example_bp.py", "exec"), namespace)

    assert namespace["FIRMWARE"] == ISSUE_88_POC_VALUE
    assert "INJECTED" not in namespace


def test_issue_88_py_string_constant_escapes():
    proto_string = r"""
    proto example
    const S = "a\\b\"c\nd\te中文";
    """
    proto = parse_string(proto_string)
    out_string = renderer_registry["py"][0](proto).render_string()

    namespace = {}
    exec(compile(out_string, "example_bp.py", "exec"), namespace)

    assert namespace["S"] == 'a\\b"c\nd\te中文'


@pytest.mark.parametrize(
    "value, expect",
    [
        ('a\\b"c\nd\te中文', '"a\\\\b\\"c\\nd\\te中文"'),
        ("\x00\x1f\x7f", '"\\000\\037\\177"'),
        ("", '""'),
    ],
)
def test_issue_88_c_go_format_str_value(value, expect):
    assert CFormatter().format_str_value(value) == expect
    assert GoFormatter().format_str_value(value) == expect


@pytest.mark.parametrize(
    "lang, expect",
    [
        ("c", '#define FIRMWARE "v1\\"; INJECTED = True; _ = \\""'),
        ("go", 'const FIRMWARE string = "v1\\"; INJECTED = True; _ = \\""'),
    ],
)
def test_issue_88_c_go_string_constant_escapes(lang, expect):
    proto = parse_string(ISSUE_88_POC_PROTO)

    found = False
    for render_class in renderer_registry[lang]:
        out_string = render_class(proto).render_string()
        if expect in out_string:
            found = True
            break

    assert found


def test_issue_88_py_docstring_injection():
    proto_string = '''
    proto example
    // """ ; INJECTED = True ; _ = """
    message Foo {
        bool a = 1;
    }
    '''
    proto = parse_string(proto_string)
    out_string = renderer_registry["py"][0](proto).render_string()

    namespace = {}
    exec(compile(out_string, "example_bp.py", "exec"), namespace)

    assert "Foo" in namespace
    assert "INJECTED" not in namespace


@pytest.mark.parametrize(
    "option",
    [
        'option py.module_name = "os\\nINJECTED = True";',
        'option py.module_name = "a.b-c";',
        'option py.module_name = "class";',
        'option c.name_prefix = "x\\n#endif\\nint evil;";',
        'option c.name_prefix = "bad-prefix";',
    ],
)
def test_issue_88_invalid_option_values(option):
    proto_string = f"proto example\n{option}\nconst A = 1;"
    with pytest.raises(InvalidOptionValue):
        parse_string(proto_string)


def test_issue_88_py_module_name_import():
    proto_string = '''
    proto example
    option py.module_name = "pkg.sub_bp";
    const A = 1;
    '''
    proto = parse_string(proto_string)
    statement = PyFormatter().format_import_statement(proto, as_name="example")
    assert statement == "import pkg.sub_bp as example"


def test_issue_88_go_package_path_escape():
    proto_string = r"""
    proto example
    option go.package_path = "a\"b";
    const A = 1;
    """
    proto = parse_string(proto_string)
    statement = GoFormatter().format_import_statement(proto)
    assert statement == 'import "a\\"b"'

