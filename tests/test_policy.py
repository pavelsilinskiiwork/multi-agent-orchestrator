import pytest

from orchestrator.policy import check_code

GOOD = "import re\n\n\ndef f(x):\n    return re.sub('a', 'b', x)\n"


def test_clean_code_passes():
    assert check_code(GOOD, "f") == []
    assert check_code('"""doc"""\nfrom collections import Counter\n\n\ndef f(x):\n    return Counter(x)\n', "f") == []


@pytest.mark.parametrize(
    "code,fragment",
    [
        ("import os\n\n\ndef f():\n    pass\n", "import not allowed: os"),
        ("from subprocess import run\n\n\ndef f():\n    pass\n", "import not allowed: subprocess"),
        ("from . import x\n\n\ndef f():\n    pass\n", "import not allowed"),
        ("def f():\n    return eval('1')\n", "name not allowed: eval"),
        ("def f():\n    return open('x').read()\n", "name not allowed: open"),
        ("def f():\n    return ().__class__.__bases__\n", "attribute not allowed: __class__"),
        ("def f():\n    pass\n\nprint('hi')\n", "top level may only contain"),
        ("x = 1\n\n\ndef f():\n    pass\n", "top level may only contain"),
        ("def g():\n    pass\n", "must define a function named f"),
        ("def f(:\n", "syntax error"),
    ],
)
def test_violations(code, fragment):
    assert any(fragment in p for p in check_code(code, "f"))
