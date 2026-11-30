"""Exercise the engine-time randomness scanner on small source snippets."""

import ast
from itertools import permutations
import sys

import pytest

from _engine_draw_scan import (
    DYNAMIC_IMPORTS,
    MAX_RESOLUTION_DEPTH,
    Modules,
    REFERENCE_NAMES,
    _dynamic_imports,
    _imports_in,
    _references_in,
    _started,
    analyse,
    check_allowlists,
    count_findings,
    draw_findings,
    draw_helpers,
    helper_calls,
)


def _kinds(source: str) -> set:
    return {kind for _, _, kind in draw_findings(source)}


@pytest.mark.parametrize(
    "source, kind",
    [
        ("import random\n", "stochastic import"),
        ("from random import uniform\nuniform()\n", "random source"),
        ("import random as rnd\nrnd.random()\n", "random source"),
        ("import secrets\n", "stochastic import"),
        ("import numpy.random as npr\nnpr.uniform()\n", "random source"),
        ("from numpy import random as r\nr.random(3)\n", "random source"),
        ("from numpy import random as r\n", "stochastic import"),
        ("from numpy.random import default_rng as g\ng(43)\n", "random source"),
        ("np.random.seed(1)\n", "random source"),
        ("import numpy as n\nn.random.default_rng(0)\n", "random source"),
        ("def f():\n    return np.random.random(3)\n", "random source"),
        ("import uuid\nuuid.uuid4()\n", "random source"),
        ("import os\nos.urandom(8)\n", "random source"),
        # Aliases, star imports and scopes.
        ("import numpy as np\nxp = np\nxp.random.uniform()\n", "random source"),
        ("r = np.random\ndef f():\n    return r.uniform()\n", "random source"),
        ("xp, k = np, 1\nxp.random.uniform()\n", "random source"),
        ("def f(xp=np):\n    return xp.random.uniform()\n", "random source"),
        ("from numpy import *\nrandom.uniform()\n", "random source"),
        ("getattr(np, 'random').uniform()\n", "random source"),
        (
            "import numpy as np\n"
            "def f():\n"
            "    return [np for np in np.random.uniform(size=2)]\n",
            "random source",
        ),
        ("if (r := np.random):\n    r.uniform()\n", "random source"),
        # A walrus in a comprehension binds outside it, to a value read inside.
        (
            "import numpy as np\n[(lib := np) for _ in [0]]\nlib.random.uniform()\n",
            "random source",
        ),
        # A name may refer to any binding that may be the one read.
        (
            "from policyengine_core.model_api import np as lib\nlib.random.uniform()\n",
            "random source",
        ),
        # An attribute of a module is what the module binds under the name.
        (
            "import policyengine_core.model_api as api\napi.np.random.uniform()\n",
            "random source",
        ),
        (
            "from policyengine_core import model_api\nmodel_api.np.random.uniform()\n",
            "random source",
        ),
        (
            "import policyengine_core.model_api as api\nlib = api.np\nlib.random.uniform()\n",
            "random source",
        ),
        (
            "import numpy as lib\n"
            "values = [lib.random.uniform() for _ in range(1)]\n"
            "lib = object()\n",
            "random source",
        ),
        (
            "import numpy as np\n"
            "class Outer:\n"
            "    np = object()\n"
            "    class Inner:\n"
            "        value = np.random.uniform()\n",
            "random source",
        ),
        (
            "class Outer:\n    hash = 1\n    class Inner:\n        key = hash('x')\n",
            "builtin hash",
        ),
        ("import numpy as lib; alias = lib; alias.random.uniform()\n", "random source"),
        (
            "try:\n"
            "    import numpy as lib\n"
            "except ImportError:\n"
            "    lib = None\n"
            "lib.random.uniform()\n",
            "random source",
        ),
        (
            "def setup():\n"
            "    global lib\n"
            "    import numpy as lib\n"
            "def f():\n"
            "    return lib.random.uniform()\n",
            "random source",
        ),
        (
            "def outer():\n"
            "    lib = None\n"
            "    def setup():\n"
            "        nonlocal lib\n"
            "        import numpy as lib\n"
            "    return lib.random.uniform()\n",
            "random source",
        ),
        # A global name skips the functions between it and the module.
        (
            "import numpy as lib\n"
            "def outer():\n"
            "    lib = None\n"
            "    def inner():\n"
            "        global lib\n"
            "        return lib.random.random()\n"
            "    return inner\n",
            "random source",
        ),
        # nonlocal names the nearest function that binds the name, not the
        # nearest function, and wherever in its body the binding is.
        (
            "def outer():\n"
            "    import numpy as lib\n"
            "    def middle():\n"
            "        def inner():\n"
            "            nonlocal lib\n"
            "            lib.random.random()\n"
            "            lib = None\n"
            "        inner()\n"
            "    middle()\n",
            "random source",
        ),
        (
            "def outer():\n"
            "    def middle():\n"
            "        def inner():\n"
            "            nonlocal lib\n"
            "            lib = None\n"
            "            return lib.random.random()\n"
            "        return inner\n"
            "    import numpy as lib\n"
            "    return middle\n",
            "random source",
        ),
        # A walrus in a nested function's annotation binds in the function
        # around it, so middle binds lib and inner reads numpy.
        (
            "import numpy as np\n"
            "def outer():\n"
            "    lib = None\n"
            "    def middle():\n"
            "        def annotated(x: (lib := np)):\n"
            "            pass\n"
            "        def inner():\n"
            "            nonlocal lib\n"
            "            return lib.random.random()\n"
            "        return inner\n"
            "    return middle\n",
            "random source",
        ),
        (
            "import numpy as np\n"
            "def outer():\n"
            "    lib = None\n"
            "    def middle():\n"
            "        def annotated() -> (lib := np):\n"
            "            pass\n"
            "        def inner():\n"
            "            nonlocal lib\n"
            "            return lib.random.random()\n"
            "        return inner\n"
            "    return middle\n",
            "random source",
        ),
        # A walrus in a lambda binds in the lambda, even inside a
        # comprehension, so middle doesn't bind lib.
        (
            "def outer():\n"
            "    import numpy as lib\n"
            "    def middle():\n"
            "        [(lambda: (lib := None)) for marker in ()]\n"
            "        def inner():\n"
            "            nonlocal lib\n"
            "            lib.random.random()\n"
            "            lib = None\n"
            "        inner()\n"
            "    middle()\n",
            "random source",
        ),
        ("if flag:\n    hash = str\nkey = hash('x')\n", "builtin hash"),
        ("key = hash('x')\nhash = str\n", "builtin hash"),
        # A deletion, or the end of an except clause, may unbind a shadow.
        ("hash = str\ndel hash\nkey = hash('x')\n", "builtin hash"),
        (
            "class A:\n    hash = str\n    del hash\n    key = hash('x')\n",
            "builtin hash",
        ),
        (
            "hash = str\n"
            "try:\n"
            "    pass\n"
            "except ValueError as hash:\n"
            "    pass\n"
            "key = hash('x')\n",
            "builtin hash",
        ),
        (
            "hash = str\n"
            "def clear():\n"
            "    global hash\n"
            "    del hash\n"
            "clear()\n"
            "key = hash('x')\n",
            "builtin hash",
        ),
        # A function's del of a global may run after a later binding.
        (
            "def clear():\n"
            "    global hash\n"
            "    del hash\n"
            "hash = str\n"
            "clear()\n"
            "key = hash('x')\n",
            "builtin hash",
        ),
        (
            "def clear():\n"
            "    global hash\n"
            "    if flag:\n"
            "        del hash\n"
            "hash = str\n"
            "clear()\n"
            "key = hash('x')\n",
            "builtin hash",
        ),
        (
            "def outer():\n"
            "    def clear():\n"
            "        global hash\n"
            "        del hash\n"
            "    return clear\n"
            "hash = str\n"
            "outer()()\n"
            "def consumer(value):\n"
            "    return hash(value)\n",
            "builtin hash",
        ),
        # Code may run before the statement creating it binds its names: a
        # decorator may call the function, a class body runs before its
        # name is bound, and an assignment's value may call a lambda in it.
        (
            "def eager(f):\n"
            "    return f('x')\n"
            "@eager\n"
            "def hash(value):\n"
            "    return hash(value)\n",
            "builtin hash",
        ),
        ("class hash:\n    answer = hash('x')\n", "builtin hash"),
        ("hash = (lambda value: hash(value))('x')\n", "builtin hash"),
        # 3.14 evaluates annotations when they are read (PEP 649), after any
        # later deletion; up to 3.13 they run with their statement.
        ("hash = str\ndef f(x: hash('x')):\n    pass\ndel hash\n", "builtin hash"),
        ("hash = str\ndef f() -> hash('x'):\n    pass\ndel hash\n", "builtin hash"),
        (
            "class C:\n"
            "    hash = str\n"
            "    def f(self, x: hash('x')):\n"
            "        pass\n"
            "    del hash\n",
            "builtin hash",
        ),
        (
            "class C:\n    hash = str\n    y: hash('x') = 1\n    del hash\n",
            "builtin hash",
        ),
        ("hash = str\ny: hash('x') = 1\ndel hash\n", "builtin hash"),
        ("def hash(x: hash('x')):\n    pass\n", "builtin hash"),
        # A statement binds its names only after evaluating them.
        ("hash = (\n    hash('x')\n)\n", "builtin hash"),
        ("def hash(\n    value=hash('x'),\n):\n    return value\n", "builtin hash"),
        ("class hash(\n    make(hash('x')),\n):\n    pass\n", "builtin hash"),
        ("(\n    hash\n) = (\n    hash('x')\n)\n", "builtin hash"),
        # An annotation alone binds no value in a module or class body.
        ("hash: int\nkey = hash('x')\n", "builtin hash"),
        (
            "import numpy as lib\nclass C:\n    lib: object\n    answer = lib.random.uniform()\n",
            "random source",
        ),
        # A function may run before a later binding, or after a deletion.
        (
            "def consumer(value):\n"
            "    return hash(value)\n"
            "answer = consumer('x')\n"
            "hash = str\n",
            "builtin hash",
        ),
        ("hash = str\ndef f(x):\n    return hash(x)\ndel hash\n", "builtin hash"),
        # A walrus in a generator expression binds around it.
        (
            "import numpy as np\nlist((lib := np) for _ in 'x')\nlib.random.uniform()\n",
            "random source",
        ),
        ("import importlib\nimportlib.import_module('random')\n", "stochastic import"),
        (
            "import importlib\nimportlib.import_module(name='random')\n",
            "stochastic import",
        ),
        ("__import__('numpy.random')\n", "stochastic import"),
        ("__import__('numpy', fromlist=['random'])\n", "stochastic import"),
        # Python iterates a fromlist, unpacked entries too.
        ("__import__('numpy', fromlist={**{'random': None}})\n", "stochastic import"),
        ("__import__('numpy', fromlist=[*('random',)])\n", "stochastic import"),
        ("__import__('numpy', fromlist={*'x', *{'random': 0}})\n", "stochastic import"),
        # At any depth.
        (
            "__import__('numpy', fromlist={**{**{'random': None}}})\n",
            "stochastic import",
        ),
        ("__import__('numpy', fromlist=[*[*('random',)]])\n", "stochastic import"),
        ("from importlib import import_module as load\nload('zlib')\n", "hash library"),
        # Hashes.
        ('key = hash("x")\n', "builtin hash"),
        ("keys = map(hash, names)\n", "builtin hash"),
        ("import builtins\nbuiltins.hash(1)\n", "builtin hash"),
        (
            "class A:\n    hash = 1\n    def m(self, x):\n        return hash(x)\n",
            "builtin hash",
        ),
        ("import hashlib\n", "hash library"),
        ("from zlib import crc32\n", "hash library"),
        ("import hashlib\ndef f(b):\n    return hashlib.sha256(b)\n", "hash use"),
        ("from zlib import crc32\ncrc32(b'x') % 12\n", "hash use"),
        ("pd.util.hash_pandas_object(df)\n", "hash use"),
        ("m = np.uint64(0x94D049BB133111EB)\n", "hash constant"),
        ("gamma = 11400714819323198485\n", "hash constant"),
        ("h = 0xCBF29CE484222325\n", "hash constant"),
        ("x = x ^ (x >> 30)\n", "xorshift"),
        ("x = (x << 13) ^ x\n", "xorshift"),
        ("x ^= x >> 30\n", "xorshift"),
        ("x = np.bitwise_xor(x, np.right_shift(x, 30))\n", "xorshift"),
        ("import zlib as z\nz.adler32(b'x')\n", "hash use"),
        ("import binascii as b\nb.crc32(b'x')\n", "hash use"),
        ("from binascii import crc_hqx\n", "hash library"),
        ("def __hash__(key):\n    return hash(key)\n", "builtin hash"),
        (
            "class Key:\n    def __hash__(self):\n"
            "        key = hash(self.id)\n        return key\n",
            "builtin hash",
        ),
        # Sampling and ids.
        ("df = df.sample(frac=0.5, random_state=1)\n", "sampling call"),
        ("df = df.sample(5)\n", "sampling call"),
        ("rng.shuffle(values)\n", "sampling call"),
        ("pick = rng.choice(5)\n", "sampling call"),
        ("month = person_id % 12\n", "id modulo"),
        ('half = person("person_id", period) % 2\n', "id modulo"),
        ("person_id %= 12\n", "id modulo"),
        ("month = np.mod(person_id, 12)\n", "id modulo"),
        ("month, _ = divmod(person_id, 12)\n", "id modulo"),
        # A call of a function that draws.
        (
            "def mix(x):\n    return x ^ (x >> 3)\ndef f(x):\n    return mix(x)\n",
            "draw helper call",
        ),
    ],
)
def test_detector_flags_each_draw_pattern(source, kind):
    assert kind in _kinds(source)


@pytest.mark.parametrize(
    "source",
    [
        "from typing import Generator\ndef f(Generator):\n    return Generator\n",
        "random = 3\nrandom + 1\n",
        "def f(random):\n    return random.random()\n",
        "def hash(x):\n    return x\nhash(1)\n",
        # A binding sure to run before a function's def hides the builtin
        # from its body; so does a binding after a deletion.
        "def hash(x):\n    return x\ndef f(x):\n    return hash(x)\n",
        "hash = str\nclass A:\n    def m(self, x):\n        return hash(x)\n",
        "hash = str\ndel hash\nhash = repr\nkey = hash('x')\n",
        "def f(x):\n    hash = str\n    del hash\n    return x\n",
        # Deleting a local leaves it unbound (UnboundLocalError); the
        # builtin stays hidden.
        "def f():\n    hash = str\n    del hash\n    return hash('x')\n",
        # Nothing can call an undecorated function before its def binds it.
        "def hash(x):\n    return hash(x - 1) if x else 0\nhash(3)\n",
        "def f(hash):\n    return hash(1)\n",
        "class A:\n    def hash(self):\n        return 1\n    def m(self):\n"
        "        return self.hash()\n",
        '"""np.random.seed is banned"""\nlabel = "np.random"\n',
        "obj.random_seed\nobj.sample()\n",
        "months = np.ceil(weeks * 12 / 52)\nposition = (month - 1 - start) % 12\n",
        "flags = x ^ y\nbits = x >> 3\nbig = 0xFFFFFFFFFFFFFFFF\n",
        "rank = person.get_rank(person.household, person_id)\n",
        'column = "%s_id" % "person"\n',
        'column = f"%s_{person_id}" % "person"\n',
        "import zlib\nzlib.decompress(b'')\n",
        "import binascii\nbinascii.hexlify(b'')\n",
        "from zlib import decompress as inflate\ninflate(b'')\n",
        "from binascii import hexlify\nhexlify(b'')\n",
        "class Key:\n    def __hash__(self):\n        return hash(7)\n",
        "import numpy as np\nnp.random_like = 1\nvalue = np.where(a, b, c)\n",
        "def f():\n    np = object()\n    return np.random\n",
        "xs = [random for random in range(3)]\n",
        "xp = object()\nxp.random.uniform()\n",
        "getattr(np, 'where')(a, b, c)\n",
        "import importlib\nimportlib.import_module('numpy')\n",
        "def helper(x):\n    return x + 1\ndef f(x):\n    return helper(x)\n",
        # A binding sure to have run hides the builtin.
        "hash = str\nkey = hash('x')\n",
        "class A:\n    hash = str\n    key = hash('x')\n",
        "def f():\n    hash = str\n    return hash('x')\n",
        # An annotation reads a binding sure to have run before its
        # statement; a deferred one in a class body also sees the class.
        "hash = str\ndef f(x: hash('x')):\n    pass\n",
        "class C:\n    hash = str\n    def f(self, x: hash('x')):\n        pass\n",
        "hash = str\ny: hash('x') = 1\n",
        # A statement's bindings count for the statements after it.
        "hash = str\nkey = (\n    hash('x')\n)\n",
        "class A:\n    hash = str\n    key = (\n        hash('x')\n    )\n",
        "def hash(x):\n    return (\n        hash(x - 1)\n    ) if x else 0\nhash(1)\n",
        # An annotated value binds; in a function an annotation alone makes
        # the name local (UnboundLocalError), hiding the builtin.
        "hash: object = str\nkey = hash('x')\n",
        "def f():\n    hash: object\n    return hash('x')\n",
        # The walrus value is the comprehension's own np, not numpy.
        "import numpy as np\n[(lib := np) for np in [object()]]\nlib.random.uniform()\n",
        # nonlocal stops at the nearest function binding the name.
        "def outer():\n"
        "    import numpy as lib\n"
        "    def middle():\n"
        "        lib = object()\n"
        "        def inner():\n"
        "            nonlocal lib\n"
        "            return lib.random.random()\n"
        "        return inner\n"
        "    return middle\n",
        # A walrus in a lambda's default binds where the comprehension runs,
        # so in middle.
        "def outer():\n"
        "    import numpy as lib\n"
        "    def middle():\n"
        "        [(lambda x=(lib := None): x) for marker in ()]\n"
        "        def inner():\n"
        "            nonlocal lib\n"
        "            return lib.random.random()\n"
        "        return inner\n"
        "    return middle\n",
    ],
)
def test_detector_skips_deterministic_code(source):
    assert draw_findings(source) == []


# Python runs these when they are used, not where they are written, so a
# later deletion of a shadowing global counts; a list comprehension runs at
# once. Each needs the syntax of the Python 3 minor version given.
@pytest.mark.parametrize(
    "source, reaches_builtin, minor",
    [
        ("hash = str\ng = (hash(v) for v in 'x')\ndel hash\nlist(g)\n", True, 11),
        ("hash = str\ng = (hash(v) for v in 'x')\nlist(g)\n", False, 11),
        ("hash = str\nkeys = [hash(v) for v in 'x']\ndel hash\n", False, 11),
        ("hash = str\ntype X = hash('x')\ndel hash\nX.__value__\n", True, 12),
        ("hash = str\ntype X = hash('x')\nX.__value__\n", False, 12),
        (
            "hash = str\n"
            "type X[T: hash('x')] = list[T]\n"
            "del hash\n"
            "X.__type_params__[0].__bound__\n",
            True,
            12,
        ),
        (
            "hash = str\n"
            "def f[T: hash('x')]():\n"
            "    pass\n"
            "del hash\n"
            "f.__type_params__[0].__bound__\n",
            True,
            12,
        ),
        (
            "hash = str\n"
            "class C[T: hash('x')]:\n"
            "    pass\n"
            "del hash\n"
            "C.__type_params__[0].__bound__\n",
            True,
            12,
        ),
        (
            "class C:\n"
            "    hash = str\n"
            "    def m[T: hash('x')](self):\n"
            "        pass\n"
            "    del hash\n"
            "C.m.__type_params__[0].__bound__\n",
            True,
            12,
        ),
        (
            "hash = str\n"
            "def f[T = hash('x')]():\n"
            "    pass\n"
            "del hash\n"
            "f.__type_params__[0].__default__\n",
            True,
            13,
        ),
    ],
)
def test_code_python_runs_when_used_sees_later_deletions(
    source, reaches_builtin, minor
):
    if sys.version_info < (3, minor):
        pytest.skip(f"needs Python 3.{minor} syntax")
    expected = {"builtin hash"} if reaches_builtin else set()
    assert {kind for _, _, kind in draw_findings(source)} == expected


# Each is the body of a function outer that binds hash = str. A class body
# that binds hash anywhere, even by an annotation alone, a del, or a later,
# conditional or failed binding, reads it from its own namespace, then the
# module's, so here the builtin; so does what the body evaluates, its
# methods' defaults and annotations and its first comprehension iterables
# included. Code nested in the class reads outer's. Each needs the syntax of
# the Python 3 minor version given.
@pytest.mark.parametrize(
    "body, reaches_builtin, minor",
    [
        ("    class C:\n        key = hash('x')\n        hash = int\n", True, 11),
        ("    class C:\n        hash: int\n        key = hash('x')\n", True, 11),
        (
            "    class C:\n"
            "        if False:\n"
            "            hash = int\n"
            "        key = hash('x')\n",
            True,
            11,
        ),
        (
            "    class C:\n"
            "        hash = int\n"
            "        del hash\n"
            "        key = hash('x')\n",
            True,
            11,
        ),
        (
            "    class C:\n"
            "        try:\n"
            "            raise ValueError\n"
            "        except ValueError as hash:\n"
            "            pass\n"
            "        key = hash('x')\n",
            True,
            11,
        ),
        (
            "    class C:\n"
            "        try:\n"
            "            del hash\n"
            "        except NameError:\n"
            "            pass\n"
            "        key = hash('x')\n",
            True,
            11,
        ),
        (
            "    class C:\n"
            "        try:\n"
            "            from no_such_module_anywhere import hash\n"
            "        except ImportError:\n"
            "            pass\n"
            "        key = hash('x')\n",
            True,
            11,
        ),
        (
            "    class C:\n"
            "        hash: int\n"
            "        y: hash('x')\n"
            "    C.__annotations__\n",
            True,
            11,
        ),
        (
            "    class C:\n"
            "        hash: int\n"
            "        def m(self, x: hash('x')):\n"
            "            pass\n"
            "    C.m.__annotations__\n",
            True,
            11,
        ),
        (
            "    class C:\n"
            "        hash: int\n"
            "        def m(self, x=hash('x')):\n"
            "            pass\n",
            True,
            11,
        ),
        (
            "    class C:\n"
            "        hash: int\n"
            "        keys = [v for v in [hash('x')]]\n",
            True,
            11,
        ),
        (
            "    class C:\n"
            "        hash: int\n"
            "        def m[T: hash('x')](self):\n"
            "            pass\n"
            "    C.m.__type_params__[0].__bound__\n",
            True,
            12,
        ),
        (
            "    class C:\n"
            "        hash: int\n"
            "        type X = hash('x')\n"
            "    C.X.__value__\n",
            True,
            12,
        ),
        # Past a nonlocal statement around the class.
        (
            "    def middle():\n"
            "        nonlocal hash\n"
            "        class C:\n"
            "            hash: int\n"
            "            key = hash('x')\n"
            "    middle()\n",
            True,
            11,
        ),
        # The class binds hash first, or not at all, or the read is in code
        # nested in the class: outer's str.
        ("    class C:\n        hash = str\n        key = hash('x')\n", False, 11),
        ("    class C:\n        key = hash('x')\n", False, 11),
        (
            "    class C:\n"
            "        hash: int\n"
            "        def m(self):\n"
            "            return hash('x')\n"
            "    C().m()\n",
            False,
            11,
        ),
        (
            "    class C:\n        hash: int\n        keys = [hash(v) for v in 'x']\n",
            False,
            11,
        ),
    ],
)
def test_a_class_body_that_binds_a_name_reads_it_from_the_module(
    body, reaches_builtin, minor
):
    if sys.version_info < (3, minor):
        pytest.skip(f"needs Python 3.{minor} syntax")
    findings = draw_findings("def outer():\n    hash = str\n" + body)
    expected = {"builtin hash"} if reaches_builtin else set()
    assert {kind for _, _, kind in findings} == expected


def test_a_reform_factory_class_reads_a_name_it_annotates_from_the_module():
    # An annotation alone makes lib local to the class body, which then
    # reads numpy from the module, not the factory's None.
    source = (
        "import numpy as lib\n"
        "def create_reform():\n"
        "    lib = None\n"
        "    class reform_variable:\n"
        "        lib: object\n"
        "        value = lib.random.uniform()\n"
        "    return reform_variable\n"
    )
    assert [kind for _, _, kind in draw_findings(source)] == ["random source"]


# A walrus binds only if it runs: in a comprehension it may run any number
# of times, in a generator expression only as it is iterated, past the first
# operand of and, or or a chained comparison only if those reach it, and in
# a conditional expression only on its branch. So these look further out,
# here to the builtin. A walrus where it is sure to run binds.
@pytest.mark.parametrize(
    "source, reaches_builtin",
    [
        ("[(hash := str) for _ in ()]\nkey = hash('x')\n", True),
        ("g = ((hash := str) for _ in 'x')\nkey = hash('x')\nlist(g)\n", True),
        ("[v for v in '' if (hash := str)]\nkey = hash('x')\n", True),
        ("{(hash := str): v for v in ()}\nkey = hash('x')\n", True),
        ("flag = False\nflag and (hash := str)\nkey = hash('x')\n", True),
        ("flag = True\nflag or (hash := str)\nkey = hash('x')\n", True),
        ("1 < 0 < (hash := str)\nkey = hash('x')\n", True),
        ("(hash := str) if False else None\nkey = hash('x')\n", True),
        ("(hash := str)\nkey = hash('x')\n", False),
        ("(hash := str) and None\nkey = hash('x')\n", False),
        ("None if (hash := str) else None\nkey = hash('x')\n", False),
        ("[] == (hash := str)\nkey = hash('x')\n", False),
    ],
)
def test_a_walrus_that_may_not_run_binds_nothing_surely(source, reaches_builtin):
    expected = {"builtin hash"} if reaches_builtin else set()
    assert {kind for _, _, kind in draw_findings(source)} == expected


def test_a_walrus_in_an_assert_binds_nothing_surely():
    # python -O drops the assert.
    source = "assert (hash := str)\nkey = hash('x')\n"
    assert [kind for _, _, kind in draw_findings(source)] == ["builtin hash"]


def test_a_type_alias_binds_its_name():
    if sys.version_info < (3, 12):
        pytest.skip("needs Python 3.12 syntax")
    # The alias isn't callable, so Python raises before any builtin runs.
    source = "type hash = str\ntry:\n    hash('x')\nexcept TypeError:\n    pass\n"
    assert draw_findings(source) == []


# Each is the body of a function outer that binds hash = str. A global
# statement in a function sends hash to the module, and so to the builtin,
# in all the code nested in that function, classes and their methods
# included. One in a class body does so in that body and what it evaluates
# (its annotations, and its methods' defaults and annotations), but not in
# the code nested in it. Python 3.11 to 3.14 read each the same way.
@pytest.mark.parametrize(
    "body, reaches_builtin",
    [
        (
            "    def middle():\n"
            "        global hash\n"
            "        def f(x: hash('x')):\n"
            "            pass\n"
            "        f.__annotations__\n"
            "    middle()\n",
            True,
        ),
        (
            "    def middle():\n"
            "        global hash\n"
            "        def f() -> hash('x'):\n"
            "            pass\n"
            "        f.__annotations__\n"
            "    middle()\n",
            True,
        ),
        (
            "    def middle():\n"
            "        global hash\n"
            "        def f(x=hash('x')):\n"
            "            pass\n"
            "    middle()\n",
            True,
        ),
        (
            "    def middle():\n"
            "        global hash\n"
            "        def f():\n"
            "            return hash('x')\n"
            "        f()\n"
            "    middle()\n",
            True,
        ),
        (
            "    def middle():\n"
            "        global hash\n"
            "        (lambda: hash('x'))()\n"
            "    middle()\n",
            True,
        ),
        (
            "    def middle():\n"
            "        global hash\n"
            "        [hash(v) for v in 'x']\n"
            "        list(hash(v) for v in 'x')\n"
            "    middle()\n",
            True,
        ),
        (
            "    def middle():\n"
            "        global hash\n"
            "        class C:\n"
            "            key = hash('x')\n"
            "    middle()\n",
            True,
        ),
        (
            "    def middle():\n"
            "        global hash\n"
            "        class C:\n"
            "            y: hash('x') = 1\n"
            "        C.__annotations__\n"
            "    middle()\n",
            True,
        ),
        (
            "    def middle():\n"
            "        global hash\n"
            "        class C:\n"
            "            def m(self):\n"
            "                return hash('x')\n"
            "        C().m()\n"
            "    middle()\n",
            True,
        ),
        (
            "    def middle():\n"
            "        global hash\n"
            "        def inner():\n"
            "            def f():\n"
            "                return hash('x')\n"
            "            f()\n"
            "        inner()\n"
            "    middle()\n",
            True,
        ),
        # inner's global skips middle's binding too.
        (
            "    def middle():\n"
            "        hash = str\n"
            "        def inner():\n"
            "            global hash\n"
            "            def f():\n"
            "                return hash('x')\n"
            "            f()\n"
            "        inner()\n"
            "    middle()\n",
            True,
        ),
        (
            "    class C:\n"
            "        global hash\n"
            "        key = hash('x')\n"
            "        keys = [v for v in [hash('x')]]\n",
            True,
        ),
        (
            "    class C:\n"
            "        global hash\n"
            "        y: hash('x')\n"
            "    C.__annotations__\n",
            True,
        ),
        (
            "    class C:\n"
            "        global hash\n"
            "        def m(self, x: hash('x')) -> hash('y'):\n"
            "            pass\n"
            "    C.m.__annotations__\n",
            True,
        ),
        # Not in the code nested in a class body.
        (
            "    class C:\n"
            "        global hash\n"
            "        def m(self):\n"
            "            return hash('x')\n"
            "    C().m()\n",
            False,
        ),
        (
            "    class C:\n"
            "        global hash\n"
            "        keys = [hash(v) for v in 'x']\n",
            False,
        ),
        (
            "    class C:\n"
            "        global hash\n"
            "        class D:\n"
            "            key = hash('x')\n",
            False,
        ),
        (
            "    class C:\n"
            "        global hash\n"
            "        y: (lambda: hash('x'))()\n"
            "    C.__annotations__\n",
            False,
        ),
        # nonlocal names outer's hash; a nested binding is the nested code's.
        (
            "    def middle():\n"
            "        nonlocal hash\n"
            "        def f():\n"
            "            return hash('x')\n"
            "        f()\n"
            "    middle()\n",
            False,
        ),
        (
            "    def middle():\n"
            "        global hash\n"
            "        def f():\n"
            "            hash = str\n"
            "            return hash('x')\n"
            "        f()\n"
            "    middle()\n",
            False,
        ),
    ],
)
def test_global_and_nonlocal_reach_the_code_nested_in_their_scope(
    body, reaches_builtin
):
    findings = draw_findings("def outer():\n    hash = str\n" + body)
    expected = {"builtin hash"} if reaches_builtin else set()
    assert {kind for _, _, kind in findings} == expected


def test_draw_helpers_are_followed_through_calls():
    source = (
        "def mix(x):\n"
        "    return x ^ (x >> 3)\n"
        "def month(x):\n"
        "    return mix(x) % 12\n"
        "def formula(x):\n"
        "    return month(x) + 1\n"
    )
    found = {(scope, kind) for _, scope, kind in draw_findings(source)}
    assert ("month", "draw helper call") in found
    assert ("formula", "draw helper call") in found
    # A function whose findings are exempt is not a draw helper.
    exempt = {("mix", "xorshift"): 1}
    found = {(scope, kind) for _, scope, kind in draw_findings(source, exempt=exempt)}
    assert found == {("mix", "xorshift")}


def test_allowlist_counts_occurrences_per_scope():
    source = (
        "def first():\n"
        "    return np.random.random()\n"
        "def second():\n"
        "    return np.random.random()\n"
    )
    counted = count_findings({"m.py": draw_findings(source)})
    one = {"m.py": {("first", "random source"): 1}}
    # An occurrence in a new function of an allowlisted file fails.
    violations, stale = check_allowlists(counted, one, {})
    assert len(violations) == 1 and "second" in violations[0] and not stale
    # A second occurrence in an allowlisted scope fails.
    twice = count_findings({"m.py": draw_findings(source.replace("second", "first"))})
    violations, _ = check_allowlists(twice, one, {})
    assert violations and "2 found, 1 allowed" in violations[0]
    # An entry that allows more than it matches is stale.
    _, stale = check_allowlists(counted, {"m.py": {("first", "random source"): 2}}, {})
    assert stale and "2 allowed, 1 found" in stale[0]


def test_reusing_an_allowed_hash_or_draw_spends_an_occurrence():
    checksum = (
        "import hashlib\n"
        "def checksum(data):\n"
        "    return hashlib.sha256(data).hexdigest()\n"
    )
    exempt = {("<module>", "hash library"): 1, ("checksum", "hash use"): 1}

    def check(source, ratchet=None):
        findings = draw_findings(source, "m.py", exempt=exempt)
        counted = count_findings({"m.py": findings})
        return check_allowlists(counted, {"m.py": ratchet or {}}, {"m.py": exempt})

    assert check(checksum) == ([], [])
    # A new function hashing ids through the exempt import fails.
    reuse = checksum + (
        "def draw(person_id):\n"
        "    return hashlib.sha256(bytes(person_id)).digest()[0] % 12\n"
    )
    violations, _ = check(reuse)
    assert any("in draw: hash use" in violation for violation in violations)
    # So does a new call of a ratcheted draw.
    legacy = checksum + (
        "def legacy(x):\n"
        "    return x ^ (x >> 3)\n"
        "def stored(x):\n"
        "    return legacy(x)\n"
    )
    ratchet = {("legacy", "xorshift"): 1, ("stored", "draw helper call"): 1}
    assert check(legacy, ratchet) == ([], [])
    violations, _ = check(legacy + "def more(x):\n    return legacy(x)\n", ratchet)
    assert any("in more: draw helper call" in violation for violation in violations)


def _package_findings(sources: dict, order=None, exempt=None) -> dict:
    """{module: findings} of a package ``pkg`` given {module: source}.

    ``order`` is the order the modules are analysed in.
    """
    modules = Modules(
        {
            f"pkg.{name}": ("pkg", lambda source=source: source)
            for name, source in sources.items()
        }
    )
    analyses = {
        name: analyse(sources[name], f"{name}.py", f"pkg.{name}", "pkg", modules)
        for name in order or sources
    }
    helpers = draw_helpers(analyses, exempt or {})
    return {
        name: sorted(analysis.findings + helper_calls(analysis, helpers))
        for name, analysis in analyses.items()
    }


def _package_kinds(sources: dict, module: str = "user") -> list:
    return [kind for _, _, kind in _package_findings(sources)[module]]


def test_named_imports_and_reexports_resolve_to_what_they_name():
    api = "import numpy as lib\nfrom numpy import random as draws\n"
    user = (
        "from .api import lib\n"
        "lib.random.uniform()\n"
        "from .api import draws as d\n"
        "d.uniform()\n"
    )
    assert _package_kinds({"api": api, "user": user}) == ["random source"] * 2
    # A draw helper re-exported by name is still a draw helper.
    helper = "def mix(x):\n    return x ^ (x >> 3)\n"
    found = _package_findings(
        {
            "a": helper,
            "b": "from .a import mix\n",
            "c": "from .b import mix\ndef consumer(x):\n    return mix(x)\n",
        }
    )
    assert ("consumer", "draw helper call") in {(s, k) for _, s, k in found["c"]}


def test_module_attributes_resolve_to_what_the_module_binds():
    # A name passed on as an attribute of another module.
    sources = {
        "api": "import numpy as lib\n",
        "bridge": "from . import api\nlib = api.lib\n",
        "user": "from .bridge import lib\nlib.random.uniform()\n",
    }
    assert _package_kinds(sources) == ["random source"]
    # A draw helper reached as an attribute of a module that re-exports it.
    found = _package_findings(
        {
            "a": "def mix(x):\n    return x ^ (x >> 3)\n",
            "b": "from .a import mix\n",
            "c": "from . import b\ndef consumer(x):\n    return b.mix(x)\n",
        }
    )
    assert ("consumer", "draw helper call") in {(s, k) for _, s, k in found["c"]}


def test_a_package_that_rebinds_its_submodules_name_resolves():
    # Both __init__ files bind w to the function pkg.w.w defines, so the
    # attribute pkg.w is that function, though "pkg.w" also names a package
    # (as policyengine_us.reforms.congress.mcdonald_rivet does).
    sources = {
        "pkg": ("pkg", "from .w import w\n"),
        "pkg.w": ("pkg.w", "from .w import w\n"),
        "pkg.w.w": ("pkg.w", "def w(x):\n    return x ^ (x >> 3)\n"),
        "pkg.user": ("pkg", "import pkg\ndef consumer(x):\n    return pkg.w(x)\n"),
    }
    # This resolution needs depth 4. A low limit makes one that expands
    # pkg.w.w.w into ever longer paths fail fast, with a recorded cut,
    # instead of searching for minutes.
    modules = Modules(
        {
            module: (package, lambda source=source: source)
            for module, (package, source) in sources.items()
        },
        max_depth=5,
    )
    analyses = {
        module: analyse(source, f"{module}.py", module, package, modules)
        for module, (package, source) in sources.items()
    }
    helpers = draw_helpers(analyses, {})
    assert "pkg.w.w.w" in helpers
    calls = helper_calls(analyses["pkg.user"], helpers)
    assert [(scope, kind) for _, scope, kind in calls] == [
        ("consumer", "draw helper call")
    ]
    assert not modules.exhausted


def test_lookups_cut_by_the_depth_limit_are_recorded():
    # lib passes along 12 re-exports, each read where it arrives. From the
    # consumer end, its lookup nests past a limit of 4 and is cut; from the
    # numpy end, kept results keep each lookup shallow. A cut is recorded, so
    # the package scan fails instead of depending on the order.
    sources = {"m0": "import numpy as lib\n"}
    sources |= {f"m{i}": f"from .m{i - 1} import lib\nlib\n" for i in range(1, 13)}
    sources["user"] = "from .m12 import lib\nlib.random.uniform()\n"
    consumer_first = list(reversed(sources))
    for order, max_depth, cut in [
        (consumer_first, 4, True),
        (list(sources), 4, False),
        (consumer_first, MAX_RESOLUTION_DEPTH, False),
    ]:
        modules = Modules(
            {
                f"pkg.{name}": ("pkg", lambda source=source: source)
                for name, source in sources.items()
            },
            max_depth=max_depth,
        )
        analyses = {
            name: analyse(sources[name], f"{name}.py", f"pkg.{name}", "pkg", modules)
            for name in order
        }
        assert bool(modules.exhausted) == cut
        if not cut:
            kinds = [kind for _, _, kind in analyses["user"].findings]
            assert kinds == ["random source"]


@pytest.mark.parametrize(
    "api",
    [
        "import numpy as lib\nleft, right = lib, 1\n",
        "import numpy as _lib\n__all__ = ['left'] + []\nleft = _lib\n",
        "import numpy as _lib\n__all__ = []\n__all__.append('left')\nleft = _lib\n",
        "import numpy as _lib\n__all__ = ('x',)\n__all__ += ['left']\nleft = _lib\n",
        "import numpy as _lib\n__all__ = names()\nleft = _lib\n",
    ],
)
def test_star_imports_bind_what_the_module_exports(api):
    user = "from .api import *\nleft.random.uniform()\n"
    assert _package_kinds({"api": api, "user": user}) == ["random source"]


def test_star_imports_bind_private_names_only_through_all():
    user = "from .api import *\n_lib.random.uniform()\n"
    assert _package_kinds({"api": "import numpy as _lib\n", "user": user}) == []
    api = "import numpy as _lib\n__all__ = ['_lib']\n"
    assert _package_kinds({"api": api, "user": user}) == ["random source"]


def test_star_imports_see_an_earlier_all_in_a_cycle():
    # Importing api first runs user while __all__ still lists lib.
    api = "import numpy as lib\n__all__ = ['lib']\nfrom . import user\n__all__ = []\n"
    user = "from .api import *\nlib.random.uniform()\n"
    assert _package_kinds({"api": api, "user": user}) == ["random source"]
    # Or before api sets __all__, when every public name it has bound is
    # exported.
    api = "import numpy as lib\nfrom . import user\n__all__ = []\n"
    assert _package_kinds({"api": api, "user": user}) == ["random source"]
    # A private name is exported only while an earlier __all__ lists it.
    api = "import numpy as _lib\n__all__ = ['_lib']\nfrom . import user\n__all__ = []\n"
    user = "from .api import *\n_lib.random.uniform()\n"
    assert _package_kinds({"api": api, "user": user}) == ["random source"]


@pytest.mark.parametrize(
    "api",
    [
        # Importing api first runs user before __all__ lists hash, or before
        # api binds it.
        "__all__ = []\nfrom . import user\nhash = str\n__all__ = ['hash']\n",
        "hash = str\n__all__ = []\nfrom . import user\n__all__ = ['hash']\n",
        "from . import user\nhash = str\n",
        # Through another module, a package's __init__, a function that
        # imports, or a literal dynamic import.
        "from . import other\nhash = str\n",
        "import pkg.sub.leaf\nhash = str\n",
        "def load():\n    from . import user\nload()\nhash = str\n",
        "import importlib\nimportlib.import_module('pkg.user')\nhash = str\n",
    ],
)
def test_star_imports_in_an_import_cycle_bind_nothing_surely(api):
    sources = {
        "api": api,
        "other": "from . import user\n",
        "sub": "from pkg import user\n",
        "sub.leaf": "",
        "user": "from .api import *\nkey = hash('x')\n",
    }
    assert _package_kinds(sources) == ["builtin hash"]
    # A module's star import of itself sees itself part-run too.
    itself = {"user": "from .user import *\nkey = hash('x')\nhash = str\n"}
    assert _package_kinds(itself) == ["builtin hash"]


def _modules_of(sources: dict) -> Modules:
    """Modules for {module: source}; a module with submodules is a package."""
    packages = {
        module: module
        if any(other.startswith(module + ".") for other in sources)
        else module.rsplit(".", 1)[0]
        for module in sources
    }
    return Modules(
        {
            module: (packages[module], lambda source=source: source)
            for module, source in sources.items()
        }
    )


def _assert_users_find(sources: dict, reaches_builtin: bool):
    """Each module that reads ``hash('x')`` finds the builtin, or not, in
    every order the modules are analysed in."""
    users = [module for module, source in sources.items() if "hash('x')" in source]
    expected = ["builtin hash"] if reaches_builtin else []
    for order in permutations(sources):
        modules = _modules_of(sources)
        analyses = {
            module: analyse(
                sources[module],
                f"{module}.py",
                module,
                modules.sources[module][0],
                modules,
            )
            for module in order
        }
        for user in users:
            assert [kind for _, _, kind in analyses[user].findings] == expected


# Some import order starts user while api is part-run: through the modules
# a star import of a package loads (what its __all__ lists, in any version
# of it, dotted names too, with the packages on the way, or every module
# below it where __all__ is built otherwise), or a dynamic import under
# another name or relative to the package its arguments give. In the
# controls no order does: without __all__ a star import of a package loads
# none of its submodules, one of the package around the importer starts
# nothing, as that has run, a dotted name loads only what it names, and a
# relative import's own package is the one its globals give.
@pytest.mark.parametrize(
    "sources, reaches_builtin",
    [
        (
            {
                "pkg": "__all__ = ['user']\n",
                "pkg.api": "from . import *\nhash = str\n",
                "pkg.user": "from .api import *\nkey = hash('x')\n",
            },
            True,
        ),
        (
            {
                "pkg.sub": "__all__ = ['leaf']\n",
                "pkg.sub.leaf": "from .. import user\n",
                "pkg.api": "from .sub import *\nhash = str\n",
                "pkg.user": "from .api import *\nkey = hash('x')\n",
            },
            True,
        ),
        (
            {
                "pkg.sub": "__all__ = ['user']\n",
                "pkg.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "from pkg.sub import *\nhash = str\n",
            },
            True,
        ),
        # Imported first, pkg.sub imports api while its __all__ lists leaf.
        (
            {
                "pkg.sub": "__all__ = ['leaf']\nfrom .. import api\n__all__ = []\n",
                "pkg.sub.leaf": "from .. import user\n",
                "pkg.api": "from .sub import *\nhash = str\n",
                "pkg.user": "from .api import *\nkey = hash('x')\n",
            },
            True,
        ),
        (
            {
                "pkg.sub": "names = ['leaf']\n__all__ = list(names)\n",
                "pkg.sub.leaf": "from .. import user\n",
                "pkg.api": "from .sub import *\nhash = str\n",
                "pkg.user": "from .api import *\nkey = hash('x')\n",
            },
            True,
        ),
        (
            {
                "pkg.api": "from importlib import import_module as load\n"
                "load('pkg.user')\n"
                "hash = str\n",
                "pkg.user": "from .api import *\nkey = hash('x')\n",
            },
            True,
        ),
        (
            {
                "pkg.api": "import importlib\n"
                "getattr(importlib, 'import_module')('pkg.user')\n"
                "hash = str\n",
                "pkg.user": "from .api import *\nkey = hash('x')\n",
            },
            True,
        ),
        (
            {
                "pkg.sub": "",
                "pkg.sub.leaf": "from .. import user\n",
                "pkg.api": "from .sub import *\nhash = str\n",
                "pkg.user": "from .api import *\nkey = hash('x')\n",
            },
            False,
        ),
        # pkg.sub started before api, so api's star import of pkg starts no
        # module again. Python cannot bind sub, part-run, and api catches it.
        (
            {
                "pkg": "__all__ = ['sub']\n",
                "pkg.sub": "from . import user\n",
                "pkg.sub.api": "try:\n"
                "    from .. import *\n"
                "except AttributeError:\n"
                "    pass\n"
                "hash = str\n",
                "pkg.sub.user": "from .api import *\nkey = hash('x')\n",
            },
            False,
        ),
        (
            {
                "pkg.sub": "__all__ = ['user']\n",
                "pkg.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__('pkg.sub', fromlist=['*'])\nhash = str\n",
            },
            True,
        ),
        (
            {
                "pkg.sub": "__all__ = ['user']\n",
                "pkg.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "from builtins import __import__ as load\n"
                "load('pkg.sub', fromlist=('*',))\n"
                "hash = str\n",
            },
            True,
        ),
        (
            {
                "pkg.sub": "__all__ = ['user']\n",
                "pkg.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__('sub', globals(), None, ['*'], 1)\nhash = str\n",
            },
            True,
        ),
        (
            {
                "pkg.sub": "__all__ = ['user']\n",
                "pkg.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__('pkg.sub', fromlist='*')\nhash = str\n",
            },
            True,
        ),
        (
            {
                "pkg.sub": "",
                "pkg.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__('pkg.sub', fromlist=['*'])\nhash = str\n",
            },
            False,
        ),
        (
            {
                "pkg.sub": "__all__ = ['branch.user']\n",
                "pkg.sub.branch": "",
                "pkg.sub.branch.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__('pkg.sub', fromlist=['*'])\nhash = str\n",
            },
            True,
        ),
        # Python loads pkg.sub.branch.user, then fails to bind 'branch.user'.
        (
            {
                "pkg.sub": "__all__ = ['branch.user']\n",
                "pkg.sub.branch": "",
                "pkg.sub.branch.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "try:\n"
                "    from .sub import *\n"
                "except AttributeError:\n"
                "    pass\n"
                "hash = str\n",
            },
            True,
        ),
        (
            {
                "pkg.sub": "__all__ = ['branch.leaf']\n",
                "pkg.sub.branch": "from . import user\n",
                "pkg.sub.branch.leaf": "",
                "pkg.sub.branch.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__('pkg.sub', fromlist=['*'])\nhash = str\n",
            },
            True,
        ),
        (
            {
                "pkg.sub": "names = ['branch.user']\n__all__ = list(names)\n",
                "pkg.sub.branch": "",
                "pkg.sub.branch.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__('pkg.sub', fromlist=['*'])\nhash = str\n",
            },
            True,
        ),
        (
            {
                "pkg.sub": "__all__ = ['branch.other']\n",
                "pkg.sub.branch": "",
                "pkg.sub.branch.other": "",
                "pkg.sub.branch.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__('pkg.sub', fromlist=['*'])\nhash = str\n",
            },
            False,
        ),
        (
            {
                "pkg.other": "",
                "pkg.other.sub": "__all__ = ['user']\n",
                "pkg.other.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__('sub', {'__package__': 'pkg.other'}, None, ['*'], 1)\n"
                "hash = str\n",
            },
            True,
        ),
        (
            {
                "pkg.other": "",
                "pkg.other.sub": "__all__ = ['user']\n",
                "pkg.other.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__('sub', {'__name__': 'pkg.other.mod'}, None, ['*'], 1)\n"
                "hash = str\n",
            },
            True,
        ),
        (
            {
                "pkg.other": "",
                "pkg.other.sub": "__all__ = ['user']\n",
                "pkg.other.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__(\n"
                "    'sub', {'__name__': 'pkg.other', '__path__': []}, None, ['*'], 1\n"
                ")\n"
                "hash = str\n",
            },
            True,
        ),
        # The last of a repeated key wins: __package__ is None, so __name__
        # gives the package.
        (
            {
                "pkg.other": "",
                "pkg.other.sub": "__all__ = ['user']\n",
                "pkg.other.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__(\n"
                "    'sub',\n"
                "    {'__package__': 'pkg', '__package__': None, '__name__': 'pkg.other.mod'},\n"
                "    None,\n"
                "    ['*'],\n"
                "    1,\n"
                ")\n"
                "hash = str\n",
            },
            True,
        ),
        # A dict fromlist is iterated by key.
        (
            {
                "pkg.other": "",
                "pkg.other.sub": "__all__ = ['user']\n",
                "pkg.other.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__('pkg.other.sub', fromlist={'*': None})\nhash = str\n",
            },
            True,
        ),
        # And so are a literal ``**`` or ``*`` entry's own items.
        (
            {
                "pkg.other": "",
                "pkg.other.sub": "__all__ = ['user']\n",
                "pkg.other.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__('pkg.other.sub', fromlist={**{'*': None}})\n"
                "hash = str\n",
            },
            True,
        ),
        (
            {
                "pkg.other": "",
                "pkg.other.sub": "__all__ = ['user']\n",
                "pkg.other.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__('pkg.other.sub', fromlist=[*['*']])\nhash = str\n",
            },
            True,
        ),
        (
            {
                "pkg.other": "",
                "pkg.other.sub": "__all__ = ['user']\n",
                "pkg.other.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__(\n"
                "    'sub', {**{'__package__': 'pkg.other'}}, None, ['*'], 1\n"
                ")\n"
                "hash = str\n",
            },
            True,
        ),
        # An empty one names nothing: no star load, so user never runs.
        (
            {
                "pkg.other": "",
                "pkg.other.sub": "__all__ = ['user']\n",
                "pkg.other.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.api": "__import__('pkg.other.sub', fromlist={**{}})\nhash = str\n",
            },
            False,
        ),
        (
            {
                "pkg.api": "import importlib\n"
                "importlib.import_module('.user', __package__)\n"
                "hash = str\n",
                "pkg.user": "from .api import *\nkey = hash('x')\n",
            },
            True,
        ),
        (
            {
                "pkg.sub": "__all__ = ['user']\n",
                "pkg.sub.user": "from pkg.api import *\nkey = hash('x')\n",
                "pkg.other": "",
                "pkg.other.sub": "__all__ = []\n",
                "pkg.api": "__import__('sub', {'__package__': 'pkg.other'}, None, ['*'], 1)\n"
                "hash = str\n",
            },
            False,
        ),
    ],
)
def test_star_imports_see_cycles_through_star_loads_and_renamed_imports(
    sources, reaches_builtin
):
    _assert_users_find({"pkg": ""} | sources, reaches_builtin)


@pytest.mark.parametrize(
    "sources, reaches_builtin",
    [
        (
            {
                "pkg": "def load():\n    from . import user\n",
                "pkg.api": "from pkg import load\nload()\nhash = str\n",
                "pkg.user": "from pkg.api import *\nkey = hash('x')\n",
            },
            True,
        ),
        (
            {
                "pkg": "from .helpers import go\ndef load():\n    go()\n",
                "pkg.helpers": "def go():\n    from . import user\n",
                "pkg.api": "from pkg import load\nload()\nhash = str\n",
                "pkg.user": "from pkg.api import *\nkey = hash('x')\n",
            },
            True,
        ),
        (
            {
                "pkg": "def load():\n    from .mid import user\n",
                "pkg.mid": "",
                "pkg.mid.api": "from pkg import load\nload()\nhash = str\n",
                "pkg.mid.user": "from pkg.mid.api import *\nkey = hash('x')\n",
            },
            True,
        ),
        (
            {
                "pkg": "def load():\n    __import__('pkg.sub', fromlist=['*'])\n",
                "pkg.api": "from pkg import load\nload()\nhash = str\n",
                "pkg.sub": "__all__ = ['user']\n",
                "pkg.sub.user": "from pkg.api import *\nkey = hash('x')\n",
            },
            True,
        ),
        (
            {
                "pkg": "load = lambda: __import__('pkg.user')\n",
                "pkg.api": "from pkg import load\nload()\nhash = str\n",
                "pkg.user": "from pkg.api import *\nkey = hash('x')\n",
            },
            True,
        ),
        (
            {
                "pkg": "loads = (__import__('pkg.user') for _ in [0])\n",
                "pkg.api": "from pkg import loads\nnext(loads)\nhash = str\n",
                "pkg.user": "from pkg.api import *\nkey = hash('x')\n",
            },
            True,
        ),
        (
            {
                "pkg": "class Loader:\n"
                "    def load(self):\n"
                "        from . import user\n",
                "pkg.api": "from pkg import Loader\nLoader().load()\nhash = str\n",
                "pkg.user": "from pkg.api import *\nkey = hash('x')\n",
            },
            True,
        ),
        (
            {
                "pkg": "from .sub import *\n",
                "pkg.sub": "__all__ = ['helpers']\n",
                "pkg.sub.helpers": "def go():\n    from .. import user\n",
                "pkg.api": "from pkg import helpers\nhelpers.go()\nhash = str\n",
                "pkg.user": "from pkg.api import *\nkey = hash('x')\n",
            },
            True,
        ),
        # pkg ran its import of other before api started; nothing api may
        # call imports user.
        (
            {
                "pkg": "from . import other\ndef load():\n    return other\n",
                "pkg.other": "VALUE = 1\n",
                "pkg.api": "from pkg import load\nload()\nhash = str\n",
                "pkg.user": "from pkg.api import *\nkey = hash('x')\n",
            },
            False,
        ),
        # pkg.mid ran, with its import of user, before api started: a
        # function's import of it starts nothing.
        (
            {
                "pkg": "def load():\n    from . import mid\n",
                "pkg.mid": "from . import user\n",
                "pkg.mid.api": "from .. import load\nhash = str\n",
                "pkg.mid.user": "from pkg.mid.api import *\nkey = hash('x')\n",
            },
            False,
        ),
    ],
)
def test_star_imports_see_cycles_through_code_the_packages_around_may_run(
    sources, reaches_builtin
):
    # The packages around a module, and what they imported as they ran, have
    # run before it, but its code may call their functions: an import in
    # one is an edge.
    _assert_users_find(sources, reaches_builtin)


# main loads pkg.helper, then api reaches it without an import, as an
# attribute of its package, and calls code in it that starts user while api
# is part-run.
@pytest.mark.parametrize(
    "api, helper",
    [
        ("import pkg\npkg.helper.go()\n", None),
        (
            "import pkg\npkg.helper.trigger\n",
            "def __getattr__(name):\n    from . import user\n",
        ),
        ("import pkg as p\np.helper.go()\n", None),
        ("import pkg\ngetattr(pkg, 'helper').go()\n", None),
        ("import sys\nsys.modules['pkg.helper'].go()\n", None),
        ("import sys\nsys.modules.get('pkg.helper').go()\n", None),
        ("__import__('pkg').helper.go()\n", None),
        ("from pkg import *\nhelper.go()\n", None),
    ],
)
def test_star_imports_see_cycles_through_modules_reached_without_an_import(api, helper):
    sources = {
        "pkg": "",
        "pkg.helper": helper or "def go():\n    from . import user\n",
        "pkg.main": "import pkg.helper\nimport pkg.api\n",
        "pkg.api": api + "hash = str\n",
        "pkg.user": "from pkg.api import *\nkey = hash('x')\n",
    }
    _assert_users_find(sources, True)


@pytest.mark.parametrize(
    "sources, reaches_builtin",
    [
        # An alias, assigned, of a package whose submodule main loaded.
        (
            {
                "pkg.sub": "",
                "pkg.sub.helper": "def go():\n    from .. import user\n",
                "pkg.main": "import pkg.sub.helper\nimport pkg.api\n",
                "pkg.api": "import pkg\nh = pkg.sub\nh.helper.go()\nhash = str\n",
                "pkg.user": "from pkg.api import *\nkey = hash('x')\n",
            },
            True,
        ),
        # An alias bound to a path below itself.
        (
            {
                "pkg.sub": "",
                "pkg.sub.helper": "def go():\n    from .. import user\n",
                "pkg.main": "import pkg.sub.helper\nimport pkg.api\n",
                "pkg.api": "import pkg\nh = pkg\nh = h.sub\nh.helper.go()\nhash = str\n",
                "pkg.user": "from pkg.api import *\nkey = hash('x')\n",
            },
            True,
        ),
        # A function in a module api imports reaches it.
        (
            {
                "pkg.helper": "def go():\n    from . import user\n",
                "pkg.x": "import pkg\ndef run():\n    pkg.helper.go()\n",
                "pkg.main": "import pkg.helper\nimport pkg.api\n",
                "pkg.api": "from pkg.x import run\nrun()\nhash = str\n",
                "pkg.user": "from pkg.api import *\nkey = hash('x')\n",
            },
            True,
        ),
        # So does a function in the package around api, by its own name for
        # its submodule.
        (
            {
                "pkg": "def load():\n    helper.go()\n",
                "pkg.helper": "def go():\n    from . import user\n",
                "pkg.main": "import pkg.helper\nimport pkg.api\n",
                "pkg.api": "from pkg import load\nload()\nhash = str\n",
                "pkg.user": "from pkg.api import *\nkey = hash('x')\n",
            },
            True,
        ),
        # The code api reaches starts nothing, or nothing that starts user.
        (
            {
                "pkg": "from . import helper\n",
                "pkg.helper": "def go():\n    return 1\n",
                "pkg.api": "import pkg\npkg.helper.go()\nhash = str\n",
                "pkg.user": "from pkg.api import *\nkey = hash('x')\n",
            },
            False,
        ),
        (
            {
                "pkg": "from . import helper\n",
                "pkg.helper": "def go():\n    from . import other\n",
                "pkg.other": "VALUE = 1\n",
                "pkg.api": "import pkg\npkg.helper.go()\nhash = str\n",
                "pkg.user": "from pkg.api import *\nkey = hash('x')\n",
            },
            False,
        ),
        # A plain module's bare name is its own, not its package's submodule.
        (
            {
                "pkg.helper": "def go():\n    from . import user\n",
                "pkg.main": "import pkg.helper\nimport pkg.api\n",
                "pkg.api": "def helper():\n    pass\nhelper()\nhash = str\n",
                "pkg.user": "from pkg.api import *\nkey = hash('x')\n",
            },
            False,
        ),
    ],
)
def test_star_imports_see_cycles_through_modules_reached_by_aliases_and_functions(
    sources, reaches_builtin
):
    _assert_users_find({"pkg": ""} | sources, reaches_builtin)


def test_a_computed_all_may_name_any_module_below_its_package():
    # __all__ holds nothing when this one runs, but a computed __all__ may
    # hold a dotted name, so a star import of the package may load any module
    # below it, and the scan errs toward reporting.
    sources = {
        "pkg": "__all__ = list([])\n",
        "pkg.sub": "from . import user\n",
        "pkg.sub.api": "from .. import *\nhash = str\n",
        "pkg.sub.user": "from .api import *\nkey = hash('x')\n",
    }
    _assert_users_find(sources, True)


@pytest.mark.parametrize(
    "source, run, later",
    [
        ("import pkg\npkg.a.f()\n", {"pkg.a"}, set()),
        ("import pkg\ndef f():\n    pkg.a.g()\n", set(), {"pkg.a"}),
        ("import pkg as p\nx = p.a\nx.b.f()\n", {"pkg.a", "pkg.a.b"}, set()),
        ("from pkg import a as b\nb.c.f()\n", {"pkg.a", "pkg.a.c"}, set()),
        ("import pkg\ng = getattr(pkg, 'a')\n", {"pkg.a"}, set()),
        ("import sys\nsys.modules['pkg.a'].f()\n", {"pkg.a"}, set()),
        ("from sys import modules\nmodules.get('pkg.a').f()\n", {"pkg.a"}, set()),
        # sys.modules holds the module itself, not its top package.
        ("import sys\nsys.modules['pkg.sub'].a.f()\n", {"pkg.sub.a"}, set()),
        ("import sys\nsys.modules.get('pkg.sub').a.f()\n", {"pkg.sub.a"}, set()),
        ("f = lambda: __import__('pkg').a.f()\n", set(), {"pkg.a"}),
        # __import__ returns the top package; import_module the module.
        ("__import__('pkg.sub').a.f()\n", {"pkg.a", "pkg.sub.a"}, set()),
        ("from pkg.sub import *\na.f()\n", {"pkg.sub.a"}, set()),
        ("pkg.a.f()\n", {"pkg.a"}, set()),
        # A name bound to a path below itself.
        ("import pkg\nx = pkg\nx = x.a\nx.b.f()\n", {"pkg.a", "pkg.a.b"}, set()),
        ("import pkg\nx = pkg.a\ny = x.b\nx = y\nx.f()\n", {"pkg.a", "pkg.a.b"}, set()),
        # y's binding reads x's, bound after it.
        (
            "import pkg\nfor i in range(2):\n    y = x if i else pkg\n    x = y.a\n"
            "y.b.f()\n",
            {"pkg.a", "pkg.a.b"},
            set(),
        ),
        # Either branch, inline or bound.
        (
            "import pkg\nh = pkg.a if c else None\nh.b.f()\n",
            {"pkg.a", "pkg.a.b"},
            set(),
        ),
        ("import pkg\nh = c or pkg.a\nh.c.f()\n", {"pkg.a", "pkg.a.c"}, set()),
        ("import pkg\nh: object = pkg.a\nh.b.f()\n", {"pkg.a", "pkg.a.b"}, set()),
        (
            "import pkg\n(h := pkg.a).b.f()\nh.c\n",
            {"pkg.a", "pkg.a.b", "pkg.a.c"},
            set(),
        ),
        # A plain module's bare name is its own, not its package's submodule.
        ("a.f()\n", set(), set()),
    ],
)
def test_references_are_split_by_when_they_may_run(source, run, later):
    tree = ast.parse(source)
    (_, run_stars), (_, later_stars) = _imports_in(tree, "pkg", "pkg.m")
    modules = {"pkg.a", "pkg.a.b", "pkg.a.c", "pkg.sub.a"}
    known = {path for module in modules for path in _started(module)}
    found = _references_in(tree, "pkg", run_stars | later_stars, known, "pkg.m")
    assert (found[0] & modules, found[1] & modules) == (run, later)


@pytest.mark.parametrize(
    "source",
    [
        "import pkg\npkg.a.f()\nx.y.z\n",
        "import pkg as p\nq = p.a\nq.b.c.f()\nimport os\nos.path.join('a')\n",
        "import sys\nsys.modules['pkg.a'].f()\nsys.modules['os'].sep\ngetattr(o, 'n')\n",
    ],
)
def test_reference_paths_stay_within_the_known_paths(source):
    # Only paths a package module may yet be named from, and the names the
    # rules read, are kept, so the binding fixpoint has finitely many paths
    # to add and ends.
    modules = {"pkg.a", "pkg.a.b"}
    known = {path for module in modules for path in _started(module)}
    run, later = _references_in(ast.parse(source), "pkg", set(), known, "pkg.m")
    assert run | later <= known | REFERENCE_NAMES


# What Python imports for each call, read from its arguments.
@pytest.mark.parametrize(
    "call, imported",
    [
        ("__import__('sub', globals(), None, ['x'], 1)", ["pkg.sub", "pkg.sub.x"]),
        (
            "__import__('sub', {'__package__': 'pkg.other'}, None, (), 1)",
            ["pkg.other.sub"],
        ),
        (
            "__import__('sub', {'__package__': None, '__name__': 'pkg.o.m'}, level=1)",
            ["pkg.o.sub"],
        ),
        (
            "__import__('sub', {'__name__': 'pkg.o', '__path__': None}, level=1)",
            ["pkg.o.sub"],
        ),
        ("__import__('sub', {'__name__': 'pkg.o.m'}, level=2)", ["pkg.sub"]),
        # The last of a repeated key wins, and None then reads as absent.
        (
            "__import__('sub', {'__package__': 'pkg', '__package__': None, "
            "'__name__': 'pkg.o.m'}, level=1)",
            ["pkg.o.sub"],
        ),
        (
            "__import__('sub', {'__package__': None, '__package__': 'pkg.o'}, level=1)",
            ["pkg.o.sub"],
        ),
        ("__import__('sub', {'__name__': 'pkg.o.m', '__name__': None}, level=1)", []),
        ("__import__('sub', globals(), None, {'x': 0}, 1)", ["pkg.sub", "pkg.sub.x"]),
        # Unpacked literal entries are read in place; computed ones give none.
        (
            "__import__('sub', globals(), None, {**{'x': 0}}, 1)",
            ["pkg.sub", "pkg.sub.x"],
        ),
        (
            "__import__('sub', globals(), None, [*computed, 'x'], 1)",
            ["pkg.sub", "pkg.sub.x"],
        ),
        ("__import__('sub', {**{'__package__': 'pkg.o'}}, level=1)", ["pkg.o.sub"]),
        (
            "__import__('sub', {'__package__': 'pkg', **{'__package__': None}, "
            "'__name__': 'pkg.o.m'}, level=1)",
            ["pkg.o.sub"],
        ),
        (
            "__import__('sub', {**{'__package__': 'pkg.o'}, **other}, level=1)",
            ["pkg.sub"],
        ),
        ("__import__('sub', {1: 0, '__package__': 'pkg.o'}, level=1)", ["pkg.o.sub"]),
        # At any depth.
        (
            "__import__('sub', globals(), None, {**{**{'x': 0}}}, 1)",
            ["pkg.sub", "pkg.sub.x"],
        ),
        (
            "__import__('sub', globals(), None, [*[*['x']]], 1)",
            ["pkg.sub", "pkg.sub.x"],
        ),
        ("__import__('sub', {**{**{'__package__': 'pkg.o'}}}, level=1)", ["pkg.o.sub"]),
        (
            "__import__('sub', {'__spec__': spec, '__name__': 'x.y'}, level=1)",
            ["pkg.sub"],
        ),
        ("__import__('sub', {'__package__': computed}, level=1)", ["pkg.sub"]),
        ("__import__('sub', {'__name__': name}, level=1)", ["pkg.sub"]),
        ("__import__('sub', {**other}, level=1)", ["pkg.sub"]),
        ("__import__('sub', mapping, level=1)", ["pkg.sub"]),
        ("__import__('sub', {}, level=1)", []),
        ("import_module('.sub', __package__)", ["pkg.sub"]),
        ("import_module('.sub', package=__spec__.parent)", ["pkg.sub"]),
        ("import_module('.sub', __name__)", ["pkg.m.sub"]),
        ("import_module('..sub', 'pkg.o')", ["pkg.sub"]),
        ("import_module('.sub', computed)", ["pkg.sub"]),
        ("import_module('.sub')", []),
        ("import_module('.sub', None)", []),
    ],
)
def test_relative_dynamic_imports_resolve_as_python_reads_them(call, imported):
    node = ast.parse(call, mode="eval").body
    names = _dynamic_imports(node, DYNAMIC_IMPORTS, "pkg", "pkg.m")
    assert [name for name in names if name.startswith("pkg.")] == imported


@pytest.mark.parametrize(
    "source, run, later",
    [
        ("import pkg.a\nclass C:\n    import pkg.b\n", {"pkg.a", "pkg.b"}, set()),
        (
            "if x:\n    import pkg.a\ntry:\n    import pkg.b\nexcept E:\n    pass\n",
            {"pkg.a", "pkg.b"},
            set(),
        ),
        ("def f():\n    import pkg.a\n", set(), {"pkg.a"}),
        ("async def f():\n    import pkg.a\n", set(), {"pkg.a"}),
        ("def f():\n    if x:\n        import pkg.a\n", set(), {"pkg.a"}),
        ("class C:\n    def m(self):\n        import pkg.a\n", set(), {"pkg.a"}),
        ("f = lambda: __import__('pkg.a')\n", set(), {"pkg.a"}),
        ("g = (__import__('pkg.a') for _ in [0])\n", set(), {"pkg.a"}),
        ("x: __import__('pkg.a')\n", set(), {"pkg.a"}),
        ("def f(x: __import__('pkg.a')): pass\n", set(), {"pkg.a"}),
        ("@__import__('pkg.a')\ndef f(): pass\n", set(), {"pkg.a"}),
    ],
)
def test_imports_are_split_by_when_they_may_run(source, run, later):
    (run_names, _), (later_names, _) = _imports_in(ast.parse(source), "pkg")
    assert (run_names, later_names) == (run, later)


@pytest.mark.parametrize(
    "minor, source",
    [
        (12, "class C[T: __import__('pkg.a')]:\n    pass\n"),
        (12, "type Alias = __import__('pkg.a')\n"),
        (13, "def f[T = __import__('pkg.a')](): pass\n"),
    ],
)
def test_type_parameters_and_aliases_may_run_later(minor, source):
    if sys.version_info < (3, minor):
        pytest.skip(f"needs Python 3.{minor}")
    (run_names, _), (later_names, _) = _imports_in(ast.parse(source), "pkg")
    assert (run_names, later_names) == (set(), {"pkg.a"})


def test_imports_in_name_star_bases_by_when_they_may_run():
    source = (
        "from .sub import *\n"
        "__import__('pkg.top', fromlist=['*'])\n"
        "def f():\n    __import__('pkg.inner', fromlist='*')\n"
    )
    (_, run_stars), (_, later_stars) = _imports_in(ast.parse(source), "pkg")
    assert (run_stars, later_stars) == ({"pkg.sub", "pkg.top"}, {"pkg.inner"})


def test_star_imports_see_all_of_a_module_whose_package_imports_the_importer():
    # Importing pkg.api starts pkg first, which runs user, whose star import
    # then runs all of api: api's import of pkg starts nothing.
    sources = {
        "pkg": ("pkg", "from . import user\n"),
        "pkg.api": ("pkg", "import pkg\nhash = str\n"),
        "pkg.user": ("pkg", "from .api import *\nkey = hash('x')\n"),
    }
    modules = Modules(
        {
            module: (package, lambda source=source: source)
            for module, (package, source) in sources.items()
        }
    )
    for module, (package, source) in sources.items():
        assert analyse(source, f"{module}.py", module, package, modules).findings == []


@pytest.mark.parametrize(
    "api",
    [
        # An earlier __all__, which a module imported in a cycle sees.
        "hash = str\n__all__ = ['hash']\nfrom . import user\n__all__ = []\n",
        "hash = str\n__all__ = ['hash']\n__all__.remove('hash')\n",
        "hash = str\n__all__ = ['hash']\n__all__.remove(name)\n",
        "if flag:\n    hash = str\n",
        "hash = str\ndel hash\n",
        "hash = str\n__all__ = names()\n",
    ],
)
def test_star_imports_may_not_bind_some_names(api):
    # So the importer looks further out, here to the builtin.
    user = "from .api import *\nkey = hash('x')\n"
    assert _package_kinds({"api": api, "user": user}) == ["builtin hash"]


@pytest.mark.parametrize(
    "api",
    [
        "hash = str\n",
        "hash = str\n__all__ = ['hash']\n",
        "from .other import hash\n",
        # other doesn't import user.
        "from . import other\nhash = str\n",
    ],
)
def test_star_imports_bind_what_the_module_surely_exports(api):
    user = "from .api import *\nkey = hash('x')\n"
    sources = {"api": api, "other": "hash = str\n", "user": user}
    assert _package_kinds(sources) == []


def test_cyclic_star_imports_resolve_in_any_order():
    sources = {
        "a": "from .b import *\nimport numpy as lib\n",
        "b": "from .a import *\n",
        "user": "from .b import *\nlib.random.uniform()\n",
    }
    results = [
        _package_findings(sources, order)
        for order in (["a", "b", "user"], ["user", "b", "a"], ["b", "user", "a"])
    ]
    assert results[0] == results[1] == results[2]
    assert [kind for _, _, kind in results[0]["user"]] == ["random source"]


@pytest.mark.parametrize(
    "sources",
    [
        {
            "a": "if flag:\n    import numpy as lib\nelse:\n    from .b import lib\n",
            "b": "from .a import lib\n",
            "other": "from .a import lib\nlib.random.uniform()\n",
            "user": "from .b import lib\nlib.random.uniform()\n",
        },
        # From via_a, a.lib leads to b.lib, then a.lib again, then b.lib,
        # which is cut: so that inner a.lib has none of b's numpy. Keeping
        # that partial answer would hide numpy from via_c, which reaches it
        # only through a.lib, whenever via_a is analysed first.
        {
            "a": "from .b import lib\n",
            "b": "if flag:\n    from .a import lib\nelse:\n    import numpy as lib\n",
            "c": "from .a import lib\n",
            "via_a": "from .a import lib\nlib.random.uniform()\n",
            "via_c": "from .c import lib\nlib.random.uniform()\n",
        },
    ],
)
def test_cyclic_named_imports_resolve_in_any_order(sources):
    results = [
        _package_findings(sources, list(order)) for order in permutations(sources)
    ]
    assert all(result == results[0] for result in results)
    for module, source in sources.items():
        if "lib.random" in source:
            assert [kind for _, _, kind in results[0][module]] == ["random source"]
