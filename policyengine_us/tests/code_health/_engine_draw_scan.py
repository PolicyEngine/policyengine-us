"""The model draws nothing while a simulation is built or run.

A formula is a pure, deterministic function of its inputs
(policyengine-core#500), and seeding does not exempt a draw. Stochastic
inputs such as take-up flags and the months a reported annual amount falls
in are drawn when the dataset is built and stored as input variables; the
model compares them with its rules. policyengine-core#519 checks formulas
for numpy and stdlib randomness when variables register, but a hand-written
integer hash of entity ids passes that check, so this scan looks for the
hash as well.

Every module of the package except tests is parsed (formulas, reforms,
simulation code, data loading, uprating and tools). A name resolves to
everything it may refer to where it is used: the targets of every binding
that may be the one read, in each scope Python looks in, so the scan errs
toward reporting. Bindings come from imports, named imports and re-exports
followed across the package, star imports, assignments of a name or
attribute chain (``xp = np``, also in tuples), default arguments, ``global``
and ``nonlocal`` (the nearest enclosing function that binds the name,
wherever in its body; either sends the name there in the code nested in
its scope too, unless that code binds the name itself), functions, lambdas
and comprehensions. An attribute
of a package module, or of a module EXTERNAL_EXPORTS maps, is what that
module binds under the name, so ``api.np.random`` is numpy's random module
where ``api`` is ``policyengine_core.model_api``. No code sees the names a
class body it is nested in binds, or its ``global`` and ``nonlocal``
statements. A module or class body looks further out
when no binding is sure to have run before the use with no ``del`` or
``except ... as`` cleanup that may come between (all are in an ``if``, loop,
``try``, ``with``, ``match`` or ``assert``, in a comprehension, past the
first operand of ``and``, ``or`` or a chained comparison, or in a branch of
a conditional expression, or the use comes first). A class body that binds
the name anywhere (an annotation alone or a ``del`` counts) then looks in
the module, never in a function around it, and so does what the body
evaluates: its annotations, its methods' defaults and annotations, and
type-parameter bounds and ``type`` values in it. A function may run
as soon as its ``def`` has run, so the scopes around it count only the
bindings before the ``def``, and every later deletion. A function's ``del``
of a name it declares ``global`` runs whenever the function is called, so
after the ``def`` it may come between any binding and any use. A generator
expression runs its body as it is iterated, so the same holds for it from
the expression (its first iterable runs at once). A class body,
a decorated function and a lambda may run before the statement that creates
them has bound its names (a decorator may call the function, and an
assignment's value may call a lambda in it), so code inside them doesn't
take those bindings as sure. Nor does a use take as sure a binding its own
statement makes (a multi-line assignment, or a default or base on a later
line of its ``def`` or ``class``): Python makes those after evaluating it,
and treating a walrus earlier in the statement the same way errs toward
reporting. An annotation is read as code that may run any time after its
statement starts, seeing a class body around it, which covers both ways
Python may evaluate it: with its statement, as up to 3.13, and whenever the
annotations are read, as 3.14 defers them (PEP 649). A type parameter's
bound or default and a ``type`` alias's value, which Python evaluates when
they are read (PEP 695, 3.12+; defaults PEP 696, 3.13+), are read the same
way. A ``type`` statement
binds its alias's name, but a type parameter's own name is not taken as
bound, which errs toward reporting. An annotation alone binds no value in a
module or class body.

So ``from numpy import random as r`` followed by ``r.random(3)`` is caught,
as are ``xp = np`` followed by ``xp.random.uniform()``, ``from
policyengine_us.model_api import np as lib`` followed by
``lib.random.uniform()``, and a ``try: import numpy as lib`` with a
fallback, while a local variable called ``random`` is not. A star import of
a package module binds its ``__all__`` (built from string literals with
``=``, ``+``, ``+=``, ``append``, ``extend``, ``insert`` or ``remove``; any
other ``__all__`` exports every name) or, without one, every name it binds
without a leading underscore. It may not bind a name an earlier or removed
``__all__`` held (an import cycle can see that one), one the module binds
only conditionally or deletes, or any name where ``__all__`` is built
otherwise, so the scan also looks further out. Where the module, while it
runs, may import the importing one (directly or through other modules,
counting every import in them, even in a function; the submodules a star
import of a package loads: the module each name its ``__all__`` lists
names below the package (``sub.leaf`` too, with ``sub``) or, where
``__all__`` is built otherwise, every module below it, and the same where
a literal ``__import__`` ``fromlist`` holds ``*`` (read as Python iterates
it: a list's, tuple's or set's elements, a dict's keys or a string's
characters, a literal ``*`` or ``**`` entry's own in its place); any call
whose literal arguments name a module as ``importlib.import_module`` or
``__import__`` would read them, whatever name the call is made under, a
relative one against its literal ``package`` (or the module's
``__package__`` or ``__name__``) or the package its ``globals`` give, as
Python reads them (``globals()`` or a dict literal, a literal ``**``
entry's own entries in its place and the last of a repeated key counting:
``__package__``, else ``__spec__``, else ``__name__`` and ``__path__``);
the packages an import starts; the code of modules it may
reach without importing them, as another module may have loaded them: an
attribute chain, ``getattr`` with a literal name, ``sys.modules`` with a
literal key, or the module a literal dynamic import returns, from a name
any import, or assignment (or walrus) of such a chain or a conditional
choice of one (``if``-``else``, ``and``, ``or``), in the module binds, a
submodule a star import of a package may bind, or in a package's
``__init__`` its own submodule; and the imports in code that may run
later, when it is called or read (functions, lambdas, generator
expressions, annotations, type parameters and ``type`` values), in the
packages around a module, which have run before it, and in the modules
they import or reach as they run, since its code may call that code), the
star import may see it part-run, before it binds a name or sets ``__all__``: it may then bind any
name the module binds without a leading underscore, and binds none surely.
EXTERNAL_EXPORTS lists the
names numpy and ``policyengine_core.model_api`` bind where they matter here;
``np``, ``numpy`` and ``pd`` are bound to numpy and pandas wherever nothing
else binds them. Reported, as (file, enclosing function or class, kind):
- ``stochastic import``: importing ``random``, ``secrets`` or
  ``numpy.random`` (or anything from them), including through
  ``importlib.import_module`` or ``__import__`` with literal arguments,
  positional or keyword (``package``, ``fromlist`` and ``level`` too);
- ``random source``: a name or attribute that resolves into ``numpy.random``,
  ``random`` or ``secrets``, or to ``uuid.uuid1``, ``uuid.uuid4`` or
  ``os.urandom``, including through ``getattr`` with a literal name;
- ``builtin hash``: a use of the unshadowed ``hash``, except a direct call
  returned from a class's ``__hash__`` method;
- ``hash library``: importing a hashing library (``hashlib``, ``uuid``, ...),
  importing a checksum from ``zlib`` or ``binascii``, or loading either
  checksum module through a dynamic import;
- ``hash use``: a name or attribute that resolves into a hash or checksum
  API, including pandas' hashing functions, so that a new use of an
  import EXEMPT allows still counts;
- ``hash constant``: an integer constant of a common hash mixer
  (splitmix64, murmur3, FNV, xxHash, PCG), which catches a copied hash;
- ``xorshift``: the step ``x ^ (x >> k)`` such mixers are built from,
  written with operators, ``^=`` or numpy's ``bitwise_xor`` and shifts;
- ``sampling call``: ``.sample(...)`` with sampling arguments, or a method
  named ``shuffle``, ``permutation``, ``choice`` and the like;
- ``id modulo``: ``... % n``, ``%=``, ``np.mod``, ``divmod`` and the like,
  where the dividend reads an id (a name or string ending ``_id``). Literal
  string formatting is ignored;
- ``draw helper call``: a use, under any name it is imported or re-exported
  as, of a top-level function of the package (one defined in an ``if`` or
  ``try`` too) whose body has a finding EXEMPT does not cover, or that
  itself uses such a function, so that calling an existing draw again also
  counts.

This is a ratchet over recognised patterns, not a proof that no
hand-written draw exists. It does not follow ``eval`` or ``exec``, imports
of a computed name (a relative dynamic import whose ``package`` or
``globals`` is computed is read against the module's own package),
package search paths changed as the code runs (a ``__path__`` assignment)
or import hooks, code outside the package (what it imports, or calls back
into), values reached through objects or containers (``self.r =
np.random`` is caught where ``np.random`` is read; a later
``self.r.uniform()`` is not; nor are functions one module sets on another
or registers for a later call), names bound otherwise than by an import or
an assignment to a plain name (unpacking, ``for``, ``with``, parameters),
the values calls return (``r =
importlib.import_module("random")`` is caught at the import; a later
``r.random()`` is not), names ``match`` patterns capture, or methods as draw
helpers. A lookup that nests deeper than MAX_RESOLUTION_DEPTH fails the scan
rather than passing unresolved.
"""

import ast
from collections import Counter
from typing import NamedTuple


# Names modules outside the package bind, where they matter here, for star
# and named imports alike. numpy's __all__ includes its random module.
EXTERNAL_EXPORTS = {
    "numpy": {"random": "numpy.random"},
    "policyengine_core.model_api": {
        "np": "numpy",
        "numpy": "numpy",
        "pd": "pandas",
        # Core's guard that raises on formula-time randomness.
        "random": "policyengine_core.commons.formulas.random",
    },
}
# What a name bound nowhere in the module refers to.
UNBOUND_NAMES = {
    "np": "numpy",
    "numpy": "numpy",
    "pd": "pandas",
    "hash": "builtins.hash",
    "getattr": "builtins.getattr",
    "__import__": "builtins.__import__",
    "divmod": "builtins.divmod",
}
DYNAMIC_IMPORTS = {"importlib.import_module", "builtins.__import__"}
XOR_FUNCTIONS = {"numpy.bitwise_xor", "operator.xor"}
SHIFT_FUNCTIONS = {
    "numpy.right_shift",
    "numpy.left_shift",
    "operator.rshift",
    "operator.lshift",
}
MOD_FUNCTIONS = {
    "numpy.mod",
    "numpy.remainder",
    "numpy.fmod",
    "operator.mod",
    "builtins.divmod",
}
STOCHASTIC_MODULES = ("numpy.random", "random", "secrets")
STOCHASTIC_CALLABLES = {"uuid.uuid1", "uuid.uuid4", "os.urandom"}
HASH_MODULES = {
    "hashlib",
    "uuid",
    "mmh3",
    "xxhash",
    "blake3",
    "crcmod",
}
CHECKSUM_MODULES = {"zlib", "binascii"}
CHECKSUM_APIS = (
    "zlib.adler32",
    "zlib.crc32",
    "binascii.crc32",
    "binascii.crc_hqx",
)
HASH_APIS = (
    "pandas.util.hash_pandas_object",
    "pandas.util.hash_array",
    "pandas.core.util.hashing",
)
SAMPLING_METHODS = {
    "shuffle",
    "permutation",
    "permuted",
    "choice",
    "choices",
    "randint",
    "randrange",
}
SAMPLING_KEYWORDS = {"n", "frac", "random_state", "weights", "replace"}
HASH_CONSTANTS = {
    # splitmix64: golden gamma and the two finalizer multipliers
    0x9E3779B97F4A7C15,
    0xBF58476D1CE4E5B9,
    0x94D049BB133111EB,
    # murmur3 fmix64 and fmix32
    0xFF51AFD7ED558CCD,
    0xC4CEB9FE1A85EC53,
    0x85EBCA6B,
    0xC2B2AE35,
    # FNV-1a 64-bit and 32-bit offset bases and primes
    0xCBF29CE484222325,
    0x100000001B3,
    0x811C9DC5,
    0x01000193,
    # xxHash64 primes
    0x9E3779B185EBCA87,
    0xC2B2AE3D27D4EB4F,
    0x165667B19E3779F9,
    0x85EBCA77C2B2AE63,
    0x27D4EB2F165667C5,
    # PCG and Knuth MMIX 64-bit LCG multiplier
    0x5851F42D4C957F2D,
}
FUNCTION_NODES = (ast.FunctionDef, ast.AsyncFunctionDef)
COMPREHENSION_NODES = (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)
TYPE_ALIAS = getattr(ast, "TypeAlias", ())  # Python 3.12+
# Statements whose bodies may not run, so a binding inside may not happen.
COMPOUND_NODES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.Try,
    ast.TryStar,
    ast.With,
    ast.AsyncWith,
    ast.Match,
)
# Lookups nested deeper than this are cut, and the package scan fails
# (test_package_lookups_stay_within_the_depth_limit).
MAX_RESOLUTION_DEPTH = 64
# What ``from module import *`` binds when the module has no __all__, and
# when its __all__ is built in a way this scan does not evaluate.
DEFAULT_PUBLIC = "names without a leading underscore"
EVERY_NAME = "every name"


def _matches(target: str, prefixes) -> bool:
    return any(
        target == prefix or target.startswith(prefix + ".") for prefix in prefixes
    )


def _is_stochastic(target: str | None) -> bool:
    if not target:
        return False
    return target in STOCHASTIC_CALLABLES or _matches(target, STOCHASTIC_MODULES)


def _is_hash_library(target: str) -> bool:
    return target.split(".")[0] in HASH_MODULES or _matches(target, CHECKSUM_APIS)


def _classify(target: str) -> str | None:
    """The kind of finding a use of ``target`` is, if any."""
    if _is_stochastic(target):
        return "random source"
    if target == "builtins.hash":
        return "builtin hash"
    if _is_hash_library(target) or _matches(target, HASH_APIS):
        return "hash use"
    return None


def _absolute(module: str, level: int, package: str | None) -> str:
    """The absolute name of a ``from`` import's module."""
    if not level:
        return module
    if package is None:
        return "." * level + module
    parts = package.split(".")
    parent = ".".join(parts[: len(parts) - level + 1])
    return f"{parent}.{module}" if module else parent


def _dotted(node):
    """('np', ['random', 'seed']) for np.random.seed, else None."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        return node.id, list(reversed(parts))
    return None


def _literal(node) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _targets(target) -> set:
    """The dotted names a binding's target may be."""
    if target is None:
        return set()
    if isinstance(target, str):
        return {target}
    return set(target.targets())


class _Alias:
    """A name bound, at ``line``, to another name or attribute chain."""

    def __init__(self, scope, value, line):
        self.scope = scope
        self.root, self.attributes = _dotted(value)
        self.line = line

    def targets(self):
        # The value is evaluated where and when the binding is made.
        roots = self.scope.modules.guarded(
            self,
            frozenset(),
            lambda: frozenset(self.scope.resolve(self.root, self.line)),
        )
        return self.scope.modules.expand_all(
            ".".join([root] + self.attributes) for root in roots
        )


class _Scope:
    """One namespace: a module, class, function, lambda or comprehension, or
    the annotations of one statement."""

    def __init__(self, kind, qualname, parent, modules, line=None):
        self.kind = kind
        self.qualname = qualname
        self.parent = parent
        self.modules = modules
        # Where the scope starts: a function's def, for instance.
        self.line = line
        # name -> [(line, target, conditional)]. The target is what the name
        # refers to (a module, function or other import), an _Alias to
        # resolve, or None for a value. A conditional binding
        # (in an if, loop, try, with or match, or a deletion) may not happen.
        self.bindings = {}
        # name -> [line] of each del or except ... as cleanup that may unbind
        # it.
        self.deletions = {}
        # name -> [line] of each def whose function may unbind it when
        # called, which may be at any time after that line.
        self.deletions_after = {}
        # For a scope that may run before the statement creating it has bound
        # its names (a class body, a decorated function, a lambda), that
        # statement's (first line, last line).
        self.unfinished = None
        # (line, module, conditional, importing module) for each star
        # import.
        self.stars = []
        # Names a global or nonlocal statement gives to another scope.
        self.declared = {}
        # For a function, lambda or class body, the names Python makes
        # local to it.
        self.local_names = frozenset()

    def bind(self, name, line, target=None, conditional=False):
        owner = self.declared.get(name)
        if owner is not None:
            # Bound in that scope whenever this one runs, which may be never.
            return owner.bind(name, line, target, conditional=True)
        self.bindings.setdefault(name, []).append((line, target, conditional))

    def delete(self, name, line):
        """Record that ``name`` may be unbound at ``line``."""
        self.bind(name, line, None, conditional=True)
        owner = self.declared.get(name, self)
        # A deletion in a function, of a name another scope binds, happens
        # when the function is called: in the owner's time, any time after
        # the def of the outermost function between them.
        called_after = None
        scope = self
        while scope is not owner:
            if scope.kind in ("function", "lambda"):
                called_after = scope.line
            scope = scope.parent
        if called_after is None:
            owner.deletions.setdefault(name, []).append(line)
        else:
            owner.deletions_after.setdefault(name, []).append(called_after)

    def own(self, name, line, deferred, unfinished=()):
        """(targets, bound, falls through) for ``name`` in this scope alone.

        The use is at ``line`` or, with ``deferred``, at any time after it;
        a None line is once the scope has run. A binding within one of the
        ``unfinished`` (first line, last line) spans may not have happened
        yet.
        """
        entries = [(entry[0], entry[2]) for entry in self.bindings.get(name, [])]
        targets = set()
        for _, target, _ in self.bindings.get(name, []):
            targets |= _targets(target)
        for star_line, base, conditional, importer in self.stars:
            provided = self.modules.star_binds(base, name, importer)
            if provided is not None:
                targets |= provided
                sure = self.modules.star_binds_surely(base, name, importer)
                entries.append((star_line, conditional or not sure))
        if not entries:
            return targets, False, True
        if self.kind not in ("module", "class"):
            # A name bound anywhere in a function is local to all of it.
            return targets, True, False
        # A module or class body looks further out unless a binding is sure
        # to have run before the use, with no deletion that may come between.
        deletions = self.deletions.get(name, [])
        deletions_after = self.deletions_after.get(name, [])

        def holds(bound_line):
            if deferred or line is None:
                return (
                    (line is None or bound_line <= line)
                    and all(deleted < bound_line for deleted in deletions)
                    and not deletions_after
                )
            return (
                bound_line < line
                and not any(bound_line <= deleted <= line for deleted in deletions)
                and not any(after <= line for after in deletions_after)
            )

        sure = [
            entry_line
            for entry_line, conditional in entries
            if not conditional
            and not any(first <= entry_line <= last for first, last in unfinished)
        ]
        return targets, True, not any(map(holds, sure))

    def resolve(self, name, line=None, deferred=False, statement=None) -> set:
        """Every dotted target ``name`` may refer to at ``line``.

        The answer errs toward reporting: the targets of every binding that
        may be the one read, in each scope Python looks in until a binding is
        sure to hold. ``deferred`` says the code may run at any time after
        ``line``. ``statement`` is the (first line, last line) of the
        statement the use is in, whose own bindings may not have happened.
        """
        targets = set()
        # The scope a global or nonlocal statement sends the name to, until
        # the lookup reaches it.
        owner = None
        first = True
        unfinished = [statement] if statement else []
        scope = self
        while scope is not None:
            if scope.kind == "annotation":
                # Up to 3.13 an annotation is evaluated with its statement.
                # 3.14 defers it to whenever the annotations are read (PEP
                # 649), any time after the statement starts, in a scope that
                # also sees a class body around it. Reading it as deferred
                # from the statement covers both, since no binding the
                # statement makes is sure (resolve).
                line, deferred = scope.line, True
                scope = scope.parent
                continue
            if scope is owner:
                owner = None
            # A global or nonlocal name skips the scopes up to the one it
            # names, and no code nested in a class body sees the names it
            # binds or declares.
            if owner is None and (first or scope.kind != "class"):
                # A global or nonlocal statement here sends the name there,
                # here and in the code nested here.
                owner = scope.declared.get(name)
                if owner is None:
                    found, bound, falls = scope.own(name, line, deferred, unfinished)
                    targets |= found
                    if bound and not falls:
                        return targets
                    if scope.kind == "class" and name in scope.local_names:
                        # A class body that binds the name reads it from its
                        # namespace, then the module's (LOAD_NAME): the
                        # functions around it are skipped.
                        owner = scope
                        while owner.parent is not None:
                            owner = owner.parent
            if scope.unfinished is not None:
                # It may run before its statement's bindings have happened.
                unfinished.append(scope.unfinished)
            if scope.kind in ("function", "lambda", "generator"):
                # A function may run as soon as its def has run, and a
                # generator expression's body as soon as it is made, so the
                # scopes around them are read as of then, and any later
                # deletion counts.
                line, deferred = scope.line, True
            first = False
            scope = scope.parent
        if name in UNBOUND_NAMES:
            targets.add(UNBOUND_NAMES[name])
        return targets


def _comprehension_walrus_targets(node) -> set:
    """Names a walrus binds anywhere in a comprehension, which Python binds
    in the function around it. A lambda inside is a scope of its own, apart
    from its defaults."""
    targets = set()
    stack = [node]
    while stack:
        child = stack.pop()
        if isinstance(child, ast.NamedExpr):
            targets.add(child.target.id)
        if isinstance(child, ast.Lambda):
            stack.extend(child.args.defaults)
            stack.extend(d for d in child.args.kw_defaults if d)
            continue
        stack.extend(ast.iter_child_nodes(child))
    return targets


def _function_locals(node) -> frozenset:
    """The names Python makes local to a function or lambda, wherever its
    body binds them: its parameters and every name bound outside nested
    scopes, less those a global or nonlocal statement sends elsewhere."""
    arguments = node.args
    parameters = arguments.posonlyargs + arguments.args + arguments.kwonlyargs
    parameters += [arguments.vararg, arguments.kwarg]
    names = {argument.arg for argument in parameters if argument is not None}
    body = node.body if isinstance(node.body, list) else [node.body]
    return frozenset(names) | _block_locals(body)


def _block_locals(body) -> frozenset:
    """The names Python makes local to a block of statements, wherever it
    binds them: every name bound outside nested scopes, an annotation alone
    and a ``del`` included, less those a global or nonlocal statement sends
    elsewhere."""
    names, declared = set(), set()
    stack = list(body)
    while stack:
        child = stack.pop()
        if isinstance(child, (ast.Global, ast.Nonlocal)):
            declared.update(child.names)
            continue
        if isinstance(child, FUNCTION_NODES + (ast.ClassDef, ast.Lambda)):
            # Only its name, decorators, defaults, annotations and bases are
            # this scope's. Up to 3.13 annotations are evaluated here, so a
            # walrus in one binds here; 3.14 defers them and refuses a walrus
            # in one, so the earlier rule covers both.
            if not isinstance(child, ast.Lambda):
                names.add(child.name)
            stack.extend(getattr(child, "decorator_list", []))
            if isinstance(child, ast.ClassDef):
                stack.extend(child.bases + [k.value for k in child.keywords])
            else:
                stack.extend(child.args.defaults)
                stack.extend(d for d in child.args.kw_defaults if d)
            if isinstance(child, FUNCTION_NODES):
                stack.extend([child.returns] if child.returns else [])
                stack.extend(
                    argument.annotation
                    for argument in ast.walk(child.args)
                    if isinstance(argument, ast.arg) and argument.annotation
                )
            continue
        if isinstance(child, COMPREHENSION_NODES):
            # Its loop variables are its own; a walrus binds here. Since 3.12
            # CPython inlines a list, set or dict comprehension (PEP 709; not a
            # generator expression), and a nested nonlocal of a loop
            # variable's name then names a cell here that only such nonlocals
            # set, not the binding further out that 3.11 and a generator
            # expression name. Following 3.11 keeps every value either can
            # read.
            names.update(_comprehension_walrus_targets(child))
            stack.append(child.generators[0].iter)
            continue
        if isinstance(child, ast.Name) and not isinstance(child.ctx, ast.Load):
            names.add(child.id)
        elif isinstance(child, (ast.Import, ast.ImportFrom)):
            names.update(
                (alias.asname or alias.name).split(".")[0]
                for alias in child.names
                if alias.name != "*"
            )
        elif isinstance(child, ast.ExceptHandler) and child.name:
            names.add(child.name)
        elif isinstance(child, (ast.MatchAs, ast.MatchStar)) and child.name:
            names.add(child.name)
        elif isinstance(child, ast.MatchMapping) and child.rest:
            names.add(child.rest)
        stack.extend(ast.iter_child_nodes(child))
    return frozenset(names - declared)


def _may_not_run(node, child) -> bool:
    """Whether ``child``, a part of ``node``, may not run when ``node`` does:
    an operand of ``and`` or ``or`` after the first, a chained comparison's
    after the second, a conditional expression's branches, and all of an
    ``assert``, which ``python -O`` drops."""
    if isinstance(node, ast.BoolOp):
        return child is not node.values[0]
    if isinstance(node, ast.Compare):
        return any(child is part for part in node.comparators[1:])
    if isinstance(node, ast.IfExp):
        return child is not node.test
    return isinstance(node, ast.Assert)


def _type_parameter_values(node) -> list:
    """The bounds and defaults of a definition's type parameters (PEP 695,
    Python 3.12+; defaults 3.13+), which Python evaluates when they are
    read."""
    values = []
    for parameter in getattr(node, "type_params", []):
        for field in ("bound", "default_value"):
            value = getattr(parameter, field, None)
            if value is not None:
                values.append(value)
    return values


def _alias(scope, value, line):
    """What binding ``value`` at ``line`` binds: an _Alias of a name or chain."""
    if value is not None and _dotted(value) is not None:
        return _Alias(scope, value, line)
    return None


def _is_all(node) -> bool:
    return isinstance(node, ast.Name) and node.id == "__all__"


def _strings(node, current):
    """The set of strings ``node`` builds, with ``current`` as __all__."""
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        values = [_literal(element) for element in node.elts]
        return None if None in values else set(values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _strings(node.left, current), _strings(node.right, current)
        return None if left is None or right is None else left | right
    if _is_all(node):
        return set(current)
    return None


class _Exports(NamedTuple):
    # Names __all__ holds once the module has run.
    final: frozenset
    # Names it held before, or that were removed, which a module importing it
    # during an import cycle may see.
    earlier: frozenset


def _public_names(tree):
    """What ``from module import *`` binds, from the module's ``__all__``.

    An _Exports, DEFAULT_PUBLIC without an ``__all__``, or EVERY_NAME for an
    ``__all__`` built other than from string literals with ``=``, ``+``,
    ``+=``, ``append``, ``extend``, ``insert`` and ``remove`` at the top
    level.
    """
    uses = {node for node in ast.walk(tree) if _is_all(node)}
    if not uses:
        return DEFAULT_PUBLIC
    names, seen, handled = set(), set(), set()
    for statement in tree.body:
        value = None
        if isinstance(statement, (ast.Assign, ast.AnnAssign)):
            targets = (
                statement.targets
                if isinstance(statement, ast.Assign)
                else [statement.target]
            )
            if len(targets) == 1 and _is_all(targets[0]) and statement.value:
                value = _strings(statement.value, names)
                if value is None:
                    return EVERY_NAME
                names = value
        elif (
            isinstance(statement, ast.AugAssign)
            and _is_all(statement.target)
            and isinstance(statement.op, ast.Add)
        ):
            value = _strings(statement.value, names)
            if value is None:
                return EVERY_NAME
            names = names | value
        elif (
            isinstance(statement, ast.Expr)
            and isinstance(statement.value, ast.Call)
            and isinstance(statement.value.func, ast.Attribute)
            and _is_all(statement.value.func.value)
        ):
            method, args = statement.value.func.attr, statement.value.args
            if method == "append" and len(args) == 1 and _literal(args[0]):
                value = {_literal(args[0])}
            elif method == "insert" and len(args) == 2 and _literal(args[1]):
                value = {_literal(args[1])}
            elif method == "extend" and len(args) == 1:
                value = _strings(args[0], names)
            elif method == "remove":
                removed = _literal(args[0]) if len(args) == 1 else None
                # Without a literal, any name may be the one removed.
                names = names - {removed} if removed else set()
                value = set()
            if value is None:
                return EVERY_NAME
            names = names | value
        if value is not None:
            handled |= {node for node in ast.walk(statement) if _is_all(node)}
            seen |= names
    if uses - handled:
        return EVERY_NAME
    return _Exports(frozenset(names), frozenset(seen - names))


class Modules:
    """The package's modules, built on demand, for names one imports from another.

    ``sources`` maps module names to (package name, a function returning the
    source). A lookup is a pure function of the sources: a cycle is cut
    where a lookup meets itself, and a result computed across a cut is not
    kept, so no answer depends on the order of lookups. A lookup nested
    deeper than ``max_depth`` is cut too, and recorded in ``exhausted``: a
    result kept from a shallower lookup could fill that cut in another order.
    """

    def __init__(self, sources: dict, external=None, max_depth=MAX_RESOLUTION_DEPTH):
        self.sources = sources
        self.external = EXTERNAL_EXPORTS if external is None else external
        self.max_depth = max_depth
        self.exhausted = set()
        self.tops = {}
        self.publics = {}
        # module -> the package modules it may start, or whose code it may
        # reach, when it runs.
        self.imported = {}
        # module -> the modules it star-imports from.
        self.star_bases = {}
        # module -> (the package modules it imports or reaches as it runs,
        # the packages it star-imports from as it runs).
        self.run_imports = {}
        # module -> (the package modules code in it that may run later
        # imports or reaches, the packages that code star-imports from).
        self.later_imports = {}
        # package -> the modules below it; every module and package around one.
        self._below = None
        self._known = None
        self._reached = {}
        # the packages around a module -> (the package modules that ran
        # before it, the package modules their later code may start).
        self._ran = {}
        self._memo = {}
        self._active = set()
        self._cuts = 0

    def top(self, module):
        if module not in self.tops:
            package, read = self.sources[module]
            tree = ast.parse(read(), filename=module)
            self.register(module, _build_scopes(tree, module, package, self)[0], tree)
        return self.tops[module]

    def register(self, module, top, tree):
        if module not in self.tops:
            self.tops[module] = top
            self.publics[module] = _public_names(tree)
            package = self._package(module)
            (run, run_stars), (later, later_stars) = _imports_in(tree, package, module)
            self._index()
            run_reached, later_reached = _references_in(
                tree, package, run_stars | later_stars, self._known, module
            )
            run, later = run | run_reached, later | later_reached
            # Its code may call a function that imports, so every import
            # counts.
            self.imported[module] = self._imports_of(module, run | later)
            self.star_bases[module] = frozenset(run_stars | later_stars)
            self.run_imports[module] = (
                self._imports_of(module, run),
                frozenset(run_stars),
            )
            self.later_imports[module] = (
                self._imports_of(module, later),
                frozenset(later_stars),
            )

    def _package(self, module):
        return self.sources.get(module, (None,))[0]

    def _imports_of(self, module, names) -> frozenset:
        """The package modules ``module`` may start, or reach, through
        ``names`` (from ``_imports_in`` and ``_references_in``): each one and
        the packages around it. The packages around ``module`` have started
        before it. Star imports' submodules are added by ``reached``."""
        started = _started(module)
        imported = set()
        for name in names:
            parts = name.split(".")
            for end in range(1, len(parts) + 1):
                prefix = ".".join(parts[:end])
                if prefix in self.sources and prefix not in started:
                    imported.add(prefix)
        return frozenset(imported)

    def reached(self, module) -> frozenset:
        """The package modules ``module`` may start while it runs, directly
        or through those it starts."""
        if module not in self._reached:
            seen, stack = set(), [module]
            while stack:
                current = stack.pop()
                self.top(current)
                fresh = (
                    self.imported[current]
                    | self.star_loads(current)
                    | self.called(current)
                ) - seen
                seen |= fresh
                stack.extend(fresh)
            self._reached[module] = frozenset(seen)
        return self._reached[module]

    def called(self, module) -> frozenset:
        """The package modules ``module``'s code may start by calling or
        reading code that may run later in the modules that ran before it:
        the packages around it, and the package modules their code, as it
        ran, imported, directly or through the modules it started."""
        around = _started(module) - {module}
        if around not in self._ran:
            ran = {package for package in around if package in self.sources}
            stack = list(ran)
            while stack:
                current = stack.pop()
                self.top(current)
                names, bases = self.run_imports[current]
                fresh = (names | self._star_children(bases)) - ran
                ran |= fresh
                stack.extend(fresh)
            starts = set()
            for current in ran:
                names, bases = self.later_imports[current]
                starts |= names | self._star_children(bases)
            self._ran[around] = (frozenset(ran), frozenset(starts))
        return self._ran[around][1] - _started(module)

    def star_loads(self, module) -> frozenset:
        """The modules ``module``'s star imports of packages may start below
        them: what each name a package's ``__all__`` lists, in any version
        of it, names below the package, with the packages on the way
        (Python imports the package's name, a dot and the listed name,
        dotted or not), or every module below it where ``__all__`` is built
        otherwise. A star import of a package without ``__all__`` starts
        none. The packages around ``module`` have started before it."""
        return self._star_children(self.star_bases[module]) - _started(module)

    def _index(self):
        if self._below is None:
            self._below, known = {}, set()
            for name in self.sources:
                known |= _started(name)
                parts = name.split(".")
                for end in range(1, len(parts)):
                    self._below.setdefault(".".join(parts[:end]), set()).add(name)
            self._known = frozenset(known)

    def _star_children(self, bases) -> frozenset:
        """The modules below them star imports from ``bases`` may start."""
        self._index()
        loads = set()
        for base in bases:
            if base not in self.sources:
                continue
            self.top(base)
            public = self.publics[base]
            if public == EVERY_NAME:
                loads |= self._below.get(base, set())
            elif isinstance(public, _Exports):
                for listed in public.final | public.earlier:
                    parts = f"{base}.{listed}".split(".")
                    for end in range(base.count(".") + 2, len(parts) + 1):
                        path = ".".join(parts[:end])
                        if path in self.sources:
                            loads.add(path)
        return frozenset(loads)

    def cyclic(self, importer, base) -> bool:
        """Whether ``importer``'s star import of ``base`` may run while
        ``base`` is still running, and see only what it has bound so far:
        when ``base`` may start ``importer``, or is it."""
        return importer == base or importer in self.reached(base)

    def guarded(self, key, cut, compute):
        """``compute()``, or ``cut`` where the lookup meets itself."""
        if key in self._memo:
            return self._memo[key]
        if key in self._active or len(self._active) > self.max_depth:
            if key not in self._active:
                self.exhausted.add(key)
            self._cuts += 1
            return cut
        self._active.add(key)
        cuts = self._cuts
        try:
            result = compute()
        finally:
            self._active.discard(key)
        if self._cuts == cuts and not isinstance(key, _Alias):
            self._memo[key] = result
        return result

    def binding(self, module, name):
        """(bound, targets, falls through) for ``module``'s top-level
        ``name`` once it ran: whether any statement binds it, what to, and
        whether it may be unbound after all."""

        def compute():
            targets, bound, falls = self.top(module).own(name, None, True)
            return bound, frozenset(targets), falls

        cut = (False, frozenset(), True)
        return self.guarded(("binding", module, name), cut, compute)

    def expand(self, target, start=1) -> frozenset:
        """``target`` and what else it names, where a prefix of it at least
        ``start`` parts long is a package module or one ``external`` maps and
        the next part is a name that module binds.

        The binding's targets, expanded, replace that prefix and name, and
        only the rest is expanded further: a dotted name is both a module
        path and a chain of attributes, and ``a.b`` may bind ``b`` to a path
        through the submodule ``a.b``.
        """

        def compute():
            found = {target}
            parts = target.split(".")
            for index in range(start, len(parts)):
                base, name = ".".join(parts[:index]), parts[index]
                if base in self.sources:
                    bound = self.binding(base, name)[1]
                else:
                    mapped = self.external.get(base, {}).get(name)
                    bound = {mapped} if mapped else set()
                for head in self.expand_all(bound):
                    named = ".".join([head] + parts[index + 1 :])
                    if named != target:
                        found |= self.expand(named, len(head.split(".")))
            return frozenset(found)

        key = ("expand", target, start)
        return self.guarded(key, frozenset({target}), compute)

    def expand_all(self, targets) -> set:
        return set().union(*map(self.expand, targets))

    def star_binds(self, base, name, importer):
        """What ``from base import *`` in ``importer`` binds ``name`` to, or
        None."""
        if base not in self.sources:
            mapped = self.external.get(base, {}).get(name)
            return {mapped} if mapped else None
        self.top(base)
        public = self.publics[base]
        if public == DEFAULT_PUBLIC:
            exported = not name.startswith("_")
        elif public == EVERY_NAME:
            exported = True
        else:
            exported = name in public.final or name in public.earlier
            if not exported and not name.startswith("_"):
                # In an import cycle it may run before base sets __all__,
                # and then binds every public name base has bound.
                exported = self.cyclic(importer, base) and self.binding(base, name)[0]
        if not exported:
            return None
        bound, targets, _ = self.binding(base, name)
        if bound:
            return set(targets)
        if isinstance(public, _Exports):
            return {f"{base}.{name}"}  # A submodule __all__ lists.
        return None

    def star_binds_surely(self, base, name, importer) -> bool:
        """Whether ``from base import *`` in ``importer``, which star_binds
        says may bind ``name``, is sure to."""
        if base not in self.sources:
            return True
        if self.cyclic(importer, base):
            return False  # It may run before base binds anything.
        public = self.publics[base]
        if public == EVERY_NAME:
            return False
        if isinstance(public, _Exports) and name not in public.final:
            return False  # Only an earlier or removed __all__ held it.
        bound, _, falls = self.binding(base, name)
        return not (bound and falls)


def _build_scopes(tree, module, package, modules):
    """(module scope, the innermost scope of every node, the (first line,
    last line) of the innermost statement around every node) of ``tree``."""
    top = _Scope("module", "<module>", None, modules)
    scope_of, statement_of = {}, {}

    def assign(target, value, scope, conditional, evaluated_in=None):
        """Bind ``target`` in ``scope`` to ``value``, evaluated in
        ``evaluated_in`` (by default ``scope``)."""
        scope_of[target] = scope
        if isinstance(target, ast.Name):
            line = target.lineno
            alias = _alias(evaluated_in or scope, value, line)
            scope.bind(target.id, line, alias, conditional)
        elif (
            isinstance(target, (ast.Tuple, ast.List))
            and isinstance(value, (ast.Tuple, ast.List))
            and len(target.elts) == len(value.elts)
        ):
            for element, element_value in zip(target.elts, value.elts):
                assign(element, element_value, scope, conditional, evaluated_in)
        else:
            visit(target, scope, conditional)

    def bind_arguments(inner, outer, arguments, line):
        positional = arguments.posonlyargs + arguments.args
        defaults = [None] * (len(positional) - len(arguments.defaults))
        defaults += arguments.defaults
        pairs = list(zip(positional, defaults))
        pairs += list(zip(arguments.kwonlyargs, arguments.kw_defaults))
        pairs += [(arguments.vararg, None), (arguments.kwarg, None)]
        for argument, default in pairs:
            if argument is not None:
                inner.bind(argument.arg, line, _alias(outer, default, line))

    def declare(inner, body):
        """Send names a global or nonlocal statement in ``body`` names to
        the scope that binds them."""
        stack = list(body)
        while stack:
            node = stack.pop()
            if isinstance(node, ast.Global):
                for name in node.names:
                    inner.declared[name] = top
            elif isinstance(node, ast.Nonlocal):
                # The nearest enclosing function that makes the name local,
                # wherever in its body it binds it; class bodies are skipped.
                for name in node.names:
                    owner = inner.parent
                    while owner is not None and not (
                        owner.kind in ("function", "lambda")
                        and name in owner.local_names
                    ):
                        owner = owner.parent
                    if owner is not None:
                        inner.declared[name] = owner
            elif not isinstance(node, FUNCTION_NODES + (ast.ClassDef, ast.Lambda)):
                stack.extend(ast.iter_child_nodes(node))

    def visit_annotations(annotations, scope, line, conditional):
        # Evaluated in the outer scope, with the statement or later (see
        # _Scope.resolve); the statement's own bindings are not sure for
        # them, as for any use in it.
        if not annotations:
            return
        inner = _Scope("annotation", scope.qualname, scope, modules, line)
        for annotation in annotations:
            visit(annotation, inner, conditional)

    def visit_function(node, scope, conditional):
        # Decorators and defaults are evaluated in the outer scope.
        outer = list(getattr(node, "decorator_list", []))
        outer += node.args.defaults + [d for d in node.args.kw_defaults if d]
        for child in outer:
            visit(child, scope, conditional)
        if not isinstance(node, ast.Lambda):
            annotations = [node.returns] if node.returns else []
            annotations += [
                argument.annotation
                for argument in ast.walk(node.args)
                if isinstance(argument, ast.arg) and argument.annotation
            ]
            annotations += _type_parameter_values(node)
            visit_annotations(annotations, scope, node.lineno, conditional)
        name = getattr(node, "name", "<lambda>")
        if not isinstance(node, ast.Lambda):
            top_level = scope.parent is None
            target = f"{module}.{name}" if top_level else None
            scope.bind(name, node.lineno, target, conditional)
        qualname = name if scope.parent is None else f"{scope.qualname}.{name}"
        kind = "lambda" if isinstance(node, ast.Lambda) else "function"
        inner = _Scope(kind, qualname, scope, modules, node.lineno)
        if getattr(node, "decorator_list", None):
            # A decorator may call the function before its name is bound. A
            # lambda's body is part of its own statement, which every use
            # in it already treats as unfinished (resolve).
            inner.unfinished = statement_span[-1]
        inner.local_names = _function_locals(node)
        body = node.body if isinstance(node.body, list) else [node.body]
        declare(inner, body)
        bind_arguments(inner, scope, node.args, node.lineno)
        for child in body:
            visit(child, inner)

    def visit_class(node, scope, conditional):
        for child in node.decorator_list + node.bases:
            visit(child, scope, conditional)
        for keyword in node.keywords:
            visit(keyword.value, scope, conditional)
        visit_annotations(_type_parameter_values(node), scope, node.lineno, conditional)
        top_level = scope.parent is None
        target = f"{module}.{node.name}" if top_level else None
        scope.bind(node.name, node.lineno, target, conditional)
        qualname = node.name if top_level else f"{scope.qualname}.{node.name}"
        inner = _Scope("class", qualname, scope, modules, node.lineno)
        inner.unfinished = statement_span[-1]
        inner.local_names = _block_locals(node.body)
        declare(inner, node.body)
        for child in node.body:
            visit(child, inner)

    def visit_comprehension(node, scope, conditional):
        # The first iterable is evaluated in the enclosing scope; the rest
        # in the comprehension's own, reported under the enclosing name.
        visit(node.generators[0].iter, scope, conditional)
        # A generator expression runs the rest when it is iterated.
        kind = "generator" if isinstance(node, ast.GeneratorExp) else "comprehension"
        inner = _Scope(kind, scope.qualname, scope, modules, node.lineno)
        # The rest may run any number of times, a generator expression's
        # only as it is iterated, so a walrus in it may not bind.
        for index, generator in enumerate(node.generators):
            scope_of[generator] = inner
            if index:
                visit(generator.iter, inner, True)
            assign(generator.target, None, inner, False)
            for condition in generator.ifs:
                visit(condition, inner, True)
        if isinstance(node, ast.DictComp):
            elements = [node.key, node.value]
        else:
            elements = [node.elt]
        for element in elements:
            visit(element, inner, True)

    # (first line, last line) of each statement being visited, innermost
    # last; a definition's decorators are part of its statement.
    statement_span = [(1, 1)]

    def visit(node, scope, conditional=False):
        if not isinstance(node, ast.stmt):
            return visit_node(node, scope, conditional)
        lines = [node.lineno]
        lines += [d.lineno for d in getattr(node, "decorator_list", [])]
        statement_span.append((min(lines), node.end_lineno))
        try:
            return visit_node(node, scope, conditional)
        finally:
            statement_span.pop()

    def visit_node(node, scope, conditional):
        scope_of[node] = scope
        statement_of[node] = statement_span[-1]
        if isinstance(node, FUNCTION_NODES + (ast.Lambda,)):
            return visit_function(node, scope, conditional)
        if isinstance(node, ast.ClassDef):
            return visit_class(node, scope, conditional)
        if isinstance(node, COMPREHENSION_NODES):
            return visit_comprehension(node, scope, conditional)
        if isinstance(node, TYPE_ALIAS):
            # Its value is evaluated when it is read, like an annotation.
            scope_of[node.name] = scope
            scope.bind(node.name.id, node.lineno, None, conditional)
            values = [node.value] + _type_parameter_values(node)
            return visit_annotations(values, scope, node.lineno, conditional)
        if isinstance(node, ast.Assign):
            visit(node.value, scope, conditional)
            for target in node.targets:
                assign(target, node.value, scope, conditional)
            return
        if isinstance(node, ast.AnnAssign):
            body = scope.kind in ("module", "class")
            if body and node.simple:
                visit_annotations([node.annotation], scope, node.lineno, conditional)
            else:
                # 3.14 never evaluates this one; earlier versions do, with
                # the statement, outside a function.
                visit(node.annotation, scope, conditional)
            if node.value is not None:
                visit(node.value, scope, conditional)
            elif body and isinstance(node.target, ast.Name):
                # An annotation alone binds no value here; in a function it
                # still makes the name local.
                scope_of[node.target] = scope
                return
            return assign(node.target, node.value, scope, conditional)
        if isinstance(node, ast.NamedExpr):
            visit(node.value, scope, conditional)
            # The target belongs to the scope around any comprehensions or
            # annotations; the value is evaluated where the expression is.
            owner = scope
            while owner.kind in ("comprehension", "generator", "annotation"):
                owner = owner.parent
            return assign(node.target, node.value, owner, conditional, scope)
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    scope.bind(alias.asname, node.lineno, alias.name, conditional)
                else:
                    root = alias.name.split(".")[0]
                    scope.bind(root, node.lineno, root, conditional)
        elif isinstance(node, ast.ImportFrom):
            base = _absolute(node.module or "", node.level, package)
            for alias in node.names:
                if alias.name == "*":
                    scope.stars.append((node.lineno, base, conditional, module))
                else:
                    # A submodule or a name base binds: expand decides.
                    name = alias.asname or alias.name
                    scope.bind(name, node.lineno, f"{base}.{alias.name}", conditional)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            scope.bind(node.id, node.lineno, None, conditional)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Del):
            scope.delete(node.id, node.lineno)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            # Python deletes the name when the handler ends.
            scope.bind(node.name, node.lineno, None, True)
            scope.delete(node.name, node.end_lineno)
        inside = conditional or isinstance(node, COMPOUND_NODES)
        for child in ast.iter_child_nodes(node):
            visit(child, scope, inside or _may_not_run(node, child))

    visit(tree, top)
    return top, scope_of, statement_of


def _reads_an_id(node) -> bool:
    if isinstance(node, ast.JoinedStr) or (
        isinstance(node, ast.Constant) and isinstance(node.value, str)
    ):
        return False  # % on a string formats text.
    for child in ast.walk(node):
        if isinstance(child, ast.Name) and child.id.endswith("_id"):
            return True
        if (
            isinstance(child, ast.Constant)
            and isinstance(child.value, str)
            and child.value.endswith("_id")
        ):
            return True
    return False


def _is_xorshift(left, right, shift_of) -> bool:
    """``x ^ (x >> k)`` or ``x ^ (x << k)``, in either order.

    ``shift_of`` gives the shifted operand of a shift, or None.
    """
    for shifted, other in ((left, right), (right, left)):
        operand = shift_of(shifted)
        if operand is not None and ast.unparse(operand) == ast.unparse(other):
            return True
    return False


def _argument(call, position, keyword):
    """The argument ``call`` passes at ``position`` or as ``keyword``."""
    if len(call.args) > position:
        return call.args[position]
    for passed in call.keywords:
        if passed.arg == keyword:
            return passed.value
    return None


def _anchor(node, module):
    """The package a literal, or the module's ``__name__``, names, else None
    (callers read anything computed, ``__package__`` or ``__spec__.parent``
    too, as the module's own package)."""
    if _literal(node) is not None:
        return _literal(node)
    if isinstance(node, ast.Name) and node.id == "__name__":
        return module
    return None


def _is_none(node) -> bool:
    return isinstance(node, ast.Constant) and node.value is None


def _dict_entries(node) -> list:
    """(key, value) for each entry of dict literal ``node``, in order, a
    literal ``**`` dict's own entries in its place; a computed ``**`` entry
    gives (None, the mapping)."""
    entries = []
    for key, value in zip(node.keys, node.values):
        if key is None and isinstance(value, ast.Dict):
            entries += _dict_entries(value)
        else:
            entries.append((key, value))
    return entries


def _iterated(node) -> list:
    """The items Python gets iterating ``node``, as far as it is literal: a
    string's characters, a list's, tuple's or set's elements and a dict's
    keys, a ``*`` or ``**`` entry's own in its place. An item that is not a
    literal string is None; a computed iterable gives none."""
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        items = []
        for element in node.elts:
            if isinstance(element, ast.Starred):
                items += _iterated(element.value)
            else:
                items.append(_literal(element))
        return items
    if isinstance(node, ast.Dict):
        return [_literal(key) for key, _ in _dict_entries(node)]
    return list(_literal(node) or "")


def _globals_package(node, package, module):
    """The package a relative ``__import__`` with ``globals`` ``node``
    imports from, as Python reads it: ``__package__``, else
    ``__spec__.parent``, else ``__name__``, the package around it unless
    ``__path__`` is set; None where it has neither, and Python raises.
    A dict literal's literal ``**`` entries are read in place; anything
    else (``globals()``, a computed mapping, or a dict literal with a
    computed key or ``**`` entry) is read as the module's own globals."""
    if not isinstance(node, ast.Dict):
        return package
    pairs = _dict_entries(node)
    if not all(isinstance(key, ast.Constant) for key, _ in pairs):
        return package
    # The last of a repeated key wins, as in the dict Python builds; a
    # None value then reads as absent. Keys that aren't strings are
    # never ones Python reads.
    entries = {key.value: value for key, value in pairs}
    given = {key: value for key, value in entries.items() if not _is_none(value)}
    if "__package__" in given:
        return _anchor(given["__package__"], module) or package
    if "__spec__" in given:
        return package
    if "__name__" not in given:
        return None
    name = _anchor(given["__name__"], module)
    if name is None:
        return package
    return name if "__path__" in entries else name.rpartition(".")[0]


def _dynamic_imports(call, called, package, module=None) -> list:
    """Absolute names a call of a dynamic import function imports, where its
    arguments are literals: ``base.*`` where an ``__import__`` ``fromlist``
    holds ``*``."""
    names = []
    if "importlib.import_module" in called:
        name = _literal(_argument(call, 0, "name"))
        given = _argument(call, 1, "package")
        relative_to = _anchor(given, module)
        if relative_to is None and given is not None and _literal(given) is None:
            # A computed package is read as the module's own; without one,
            # Python raises.
            relative_to = None if _is_none(given) else package
        if name and name.startswith("."):
            level = len(name) - len(name.lstrip("."))
            names.append(_absolute(name.lstrip("."), level, relative_to))
        elif name:
            names.append(name)
    if "builtins.__import__" in called:
        name = _literal(_argument(call, 0, "name"))
        level = _argument(call, 4, "level")
        level = level.value if isinstance(level, ast.Constant) else 0
        if name is not None and isinstance(level, int):
            relative_to = _globals_package(
                _argument(call, 1, "globals"), package, module
            )
            base = _absolute(name, level, relative_to) if level else name
            names.append(base)
            items = _iterated(_argument(call, 3, "fromlist"))
            names += [f"{base}.{item}" for item in items if item]
    return names


# Code that may run after the statement holding it, when it is called or
# read, so after the module has run: as may annotations (deferred from 3.14),
# type parameters and ``type`` values.
LATER_NODES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.GeneratorExp)
LATER_FIELDS = ("annotation", "type_params")


def _later_walk(tree):
    """(node, whether it may run later) for every node of ``tree``: in a
    function, lambda or generator expression (with its decorators, defaults
    and first iterable, which run at once, to be safe), an annotation, type
    parameters or a ``type`` alias."""
    stack = [(tree, False)]
    while stack:
        node, later = stack.pop()
        yield node, later
        later = later or isinstance(node, LATER_NODES) or isinstance(node, TYPE_ALIAS)
        for field, value in ast.iter_fields(node):
            for child in value if isinstance(value, list) else [value]:
                if isinstance(child, ast.AST):
                    stack.append((child, later or field in LATER_FIELDS))


def _imports_in(tree, package, module=None):
    """((names, star bases) of the imports that run with ``tree``'s module,
    (names, star bases) of those in code that may run later (``_later_walk``).

    Names are absolute, as an import, or a call whose literal arguments name
    a module as ``importlib.import_module`` or ``__import__`` would read
    them, imports them, whatever name the call is made under: an alias, a
    re-export or ``getattr`` may make it one. Star bases are the packages a
    star import, or ``__import__`` with ``*`` in its ``fromlist``, loads
    from."""
    found = {False: (set(), set()), True: (set(), set())}
    for node, later in _later_walk(tree):
        names, stars = found[later]
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = _absolute(node.module or "", node.level, package)
            names.add(base)
            names.update(f"{base}.{alias.name}" for alias in node.names)
            if any(alias.name == "*" for alias in node.names):
                stars.add(base)
        elif isinstance(node, ast.Call):
            for name in _dynamic_imports(node, DYNAMIC_IMPORTS, package, module):
                names.add(name)
                if name.endswith(".*"):
                    stars.add(name[: -len(".*")])
    return found[False], found[True]


# What _references_in's rules read, with the paths on the way.
REFERENCE_NAMES = frozenset(
    {"getattr", "builtins", "builtins.getattr", "sys", "sys.modules", "sys.modules.get"}
)


def _references_in(tree, package, stars, known, module=None):
    """(paths code that runs with ``tree``'s module may name, paths code that
    may run later may name; ``_later_walk``).

    Another module may have loaded a module, which is then an attribute of
    its package, so code can reach it, and call its functions, without
    importing it. Each name, attribute chain, ``getattr`` with a literal
    name, ``sys.modules`` read with a literal key (``[]`` or ``get``) and
    literal dynamic import (the module or its top package, which it
    returns), and each branch of a conditional expression, ``and`` or
    ``or``, names every path its first name may: what any import in the
    module, or assignment of such an expression (or walrus), binds the name
    to (an assignment may name the name itself, as in ``x = x.sub``), the name
    itself, the name below each package in ``stars`` (a star import of a
    package binds its loaded submodules), and in a package's ``__init__``
    the name below the package. Only paths in ``known`` (each package module
    and the packages around it), from which a module may yet be named, and
    those the rules read are kept. Which paths are package modules is the
    caller's to say."""
    bound = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.asname or alias.name.split(".")[0]
                bound.setdefault(name, []).append(alias.name if alias.asname else name)
        elif isinstance(node, ast.ImportFrom):
            base = _absolute(node.module or "", node.level, package)
            for alias in node.names:
                if alias.name != "*":
                    name = alias.asname or alias.name
                    bound.setdefault(name, []).append(f"{base}.{alias.name}")
        elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name) and node.value is not None:
                    bound.setdefault(target.id, []).append(node.value)
    around = list(stars) + ([package] if package and module in (None, package) else [])
    keep = known | REFERENCE_NAMES
    names = {}

    def name_paths(name):
        if name not in names:
            names[name] = ({name} | {f"{base}.{name}" for base in around}) & keep
        return names[name]

    def paths(node):
        return _paths(node) & keep

    def _paths(node):
        if isinstance(node, ast.Name):
            return name_paths(node.id)
        if isinstance(node, ast.Attribute):
            return {f"{path}.{node.attr}" for path in paths(node.value)}
        if isinstance(node, ast.Subscript):
            key = _literal(node.slice)
            if key and "sys.modules" in paths(node.value):
                return {key}
            return set()
        if isinstance(node, ast.IfExp):
            return paths(node.body) | paths(node.orelse)
        if isinstance(node, ast.BoolOp):
            return set().union(*map(paths, node.values))
        if isinstance(node, ast.NamedExpr):
            return paths(node.value)
        if not isinstance(node, ast.Call):
            return set()
        called = paths(node.func)
        if called & {"getattr", "builtins.getattr"} and len(node.args) >= 2:
            attribute = _literal(node.args[1])
            if attribute:
                return {f"{path}.{attribute}" for path in paths(node.args[0])}
        if "sys.modules.get" in called and node.args and _literal(node.args[0]):
            return {_literal(node.args[0])}
        returned = set()
        for name in _dynamic_imports(node, DYNAMIC_IMPORTS, package, module):
            if not name.endswith(".*"):
                returned |= {name, name.split(".")[0]}
        return returned

    # Bind each name to what its imports and assignments name, until no
    # path is new: kept paths are finite, so this ends.
    changed = True
    while changed:
        changed = False
        for name, values in bound.items():
            for value in values:
                fresh = ({value} & keep if isinstance(value, str) else paths(value)) - (
                    name_paths(name)
                )
                if fresh:
                    names[name] |= fresh
                    changed = True

    found = {False: set(), True: set()}
    for node, later in _later_walk(tree):
        if isinstance(node, (ast.Name, ast.Attribute, ast.Subscript, ast.Call)):
            found[later] |= paths(node)
    return found[False], found[True]


def _started(module) -> frozenset:
    """``module`` and the packages around it, which start before it runs."""
    parts = module.split(".")
    return frozenset(".".join(parts[:end]) for end in range(1, len(parts) + 1))


class Analysis(NamedTuple):
    module: str
    # (line, enclosing scope, kind), without draw helper calls.
    findings: list
    # (line, enclosing scope, targets) for each use that may name something
    # in the package.
    references: list
    # Names of the module's top-level functions, also those defined in an
    # if or try.
    functions: list
    # (line, absolute module name) for each import, static or literal dynamic.
    imports: list


def analyse(
    source: str,
    filename: str = "<string>",
    module: str = "m",
    package: str | None = None,
    modules: Modules | None = None,
) -> Analysis:
    """Draw patterns, package references and imports of one module.

    ``modules`` resolves names imported from other package modules; without
    it the module stands alone.
    """
    tree = ast.parse(source, filename=filename)
    if modules is None:
        modules = Modules({module: (package, lambda: source)})
    top, scope_of, statement_of = _build_scopes(tree, module, package, modules)
    modules.register(module, top, tree)
    parents = {
        child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)
    }
    root_package = module.split(".")[0] + "."
    findings, references, imports = [], [], []

    def scope_for(node):
        while node not in scope_of:
            node = parents[node]
        return scope_of[node]

    def statement_for(node):
        while node not in statement_of:
            node = parents[node]
        return statement_of[node]

    def report(node, kind):
        findings.append((node.lineno, scope_for(node).qualname, kind))

    def returns_hash_from_hash_method(node):
        call = parents.get(node)
        if (
            not isinstance(call, ast.Call)
            or call.func is not node
            or not isinstance(parents.get(call), ast.Return)
        ):
            return False
        scope = scope_for(node)
        return (
            scope.kind == "function"
            and scope.parent.kind == "class"
            and scope.qualname.endswith(".__hash__")
        )

    def report_targets(node, targets):
        kinds = {_classify(target) for target in targets} - {None}
        if "builtin hash" in kinds and returns_hash_from_hash_method(node):
            kinds.remove("builtin hash")
        for kind in sorted(kinds):
            report(node, kind)

    def targets_of(node) -> set:
        dotted = _dotted(node)
        if dotted is None:
            return set()
        root, attributes = dotted
        return modules.expand_all(
            ".".join([target] + attributes)
            for target in scope_for(node).resolve(
                root, node.lineno, statement=statement_for(node)
            )
        )

    def shift_of(node):
        if isinstance(node, ast.BinOp) and isinstance(
            node.op, (ast.RShift, ast.LShift)
        ):
            return node.left
        if isinstance(node, ast.Call) and node.args:
            if targets_of(node.func) & SHIFT_FUNCTIONS:
                return node.args[0]
        return None

    def check_import(node, name, *, dynamic=False):
        imports.append((node.lineno, name))
        if _is_stochastic(name):
            report(node, "stochastic import")
        # A dynamic module load can hand back an unresolved module object.
        # A static import lets us report only the checksums it imports or uses.
        elif _is_hash_library(name) or (dynamic and name in CHECKSUM_MODULES):
            report(node, "hash library")

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                check_import(node, alias.name)
        elif isinstance(node, ast.ImportFrom):
            base = _absolute(node.module or "", node.level, package)
            names = [base] + [f"{base}.{alias.name}" for alias in node.names]
            imports.extend((node.lineno, name) for name in names)
            if any(map(_is_stochastic, names)):
                report(node, "stochastic import")
            elif any(map(_is_hash_library, names)) or (
                base in CHECKSUM_MODULES
                and any(alias.name == "*" for alias in node.names)
            ):
                report(node, "hash library")
        elif isinstance(node, (ast.Name, ast.Attribute)) and isinstance(
            node.ctx, ast.Load
        ):
            parent = parents.get(node)
            if isinstance(parent, ast.Attribute) and parent.value is node:
                continue  # Only the whole chain counts.
            targets = targets_of(node)
            report_targets(node, targets)
            named = frozenset(t for t in targets if t.startswith(root_package))
            if named:
                references.append((node.lineno, scope_for(node).qualname, named))
        if isinstance(node, ast.Call):
            func = node.func
            called = targets_of(func)
            if called & DYNAMIC_IMPORTS:
                for name in _dynamic_imports(node, called, package, module):
                    check_import(node, name, dynamic=True)
            if "builtins.getattr" in called and len(node.args) >= 2:
                attribute = _literal(node.args[1])
                if attribute:
                    owners = targets_of(node.args[0])
                    report_targets(
                        node,
                        modules.expand_all(f"{owner}.{attribute}" for owner in owners),
                    )
            if called & XOR_FUNCTIONS and len(node.args) == 2:
                if _is_xorshift(*node.args, shift_of):
                    report(node, "xorshift")
            if called & MOD_FUNCTIONS and node.args and _reads_an_id(node.args[0]):
                report(node, "id modulo")
            if isinstance(func, ast.Attribute):
                keywords = {keyword.arg for keyword in node.keywords}
                if func.attr in SAMPLING_METHODS or (
                    func.attr == "sample"
                    and (node.args or keywords & SAMPLING_KEYWORDS)
                ):
                    report(node, "sampling call")
        elif isinstance(node, ast.Constant):
            value = node.value
            if (
                isinstance(value, int)
                and not isinstance(value, bool)
                and value in HASH_CONSTANTS
            ):
                report(node, "hash constant")
        elif isinstance(node, (ast.BinOp, ast.AugAssign)):
            left = node.left if isinstance(node, ast.BinOp) else node.target
            right = node.right if isinstance(node, ast.BinOp) else node.value
            if isinstance(node.op, ast.BitXor) and _is_xorshift(left, right, shift_of):
                report(node, "xorshift")
            if isinstance(node.op, ast.Mod) and _reads_an_id(left):
                report(node, "id modulo")
    functions = [
        node.name
        for node in ast.walk(tree)
        if isinstance(node, FUNCTION_NODES) and scope_of.get(node) is top
    ]
    return Analysis(module, findings, references, functions, imports)


def helper_calls(analysis: Analysis, helpers) -> list:
    """(line, scope, "draw helper call") for each use of a draw helper."""
    return [
        (line, scope, "draw helper call")
        for line, scope, targets in analysis.references
        if any(_matches(target, helpers) for target in targets)
    ]


def draw_helpers(analyses: dict, exempt: dict) -> set:
    """Top-level functions with a finding ``exempt`` does not cover.

    A function that uses one of them is one too, so this is a fixed point
    over the package.
    """
    helpers = set()
    while True:
        added = set()
        for relative, analysis in analyses.items():
            allowed = exempt.get(relative, {})
            counted = Counter(
                (scope, kind)
                for _, scope, kind in analysis.findings
                + helper_calls(analysis, helpers)
            )
            for name in analysis.functions:
                target = f"{analysis.module}.{name}"
                if target not in helpers and any(
                    count > allowed.get(key, 0)
                    for key, count in counted.items()
                    if key[0] == name or key[0].startswith(name + ".")
                ):
                    added.add(target)
        if not added:
            return helpers
        helpers |= added


def draw_findings(source: str, filename: str = "<string>", exempt=None) -> list:
    """(line, enclosing scope, kind) for every draw pattern in ``source``.

    ``exempt`` is the file's EXEMPT entries, which decide which of its
    functions are draw helpers.
    """
    analysis = analyse(source, filename)
    helpers = draw_helpers({filename: analysis}, {filename: exempt or {}})
    return sorted(analysis.findings + helper_calls(analysis, helpers))


def count_findings(findings_by_file: dict) -> dict:
    """{file: {(scope, kind): [lines]}} from {file: draw_findings(...)}."""
    counted = {}
    for relative, findings in findings_by_file.items():
        for line, scope, kind in findings:
            counted.setdefault(relative, {}).setdefault((scope, kind), []).append(line)
    return counted


def check_allowlists(counted: dict, ratchet: dict, exempt: dict):
    """(violations, stale entries) of counted findings against the lists."""
    violations, stale = [], []
    allowed = {}
    for allowlist in (ratchet, exempt):
        for relative, entries in allowlist.items():
            for key, count in entries.items():
                allowed[(relative, key)] = allowed.get((relative, key), 0) + count
    for relative, entries in sorted(counted.items()):
        for (scope, kind), lines in sorted(entries.items()):
            limit = allowed.get((relative, (scope, kind)), 0)
            if len(lines) > limit:
                violations.append(
                    f"{relative}:{','.join(map(str, lines))} in {scope}: {kind} "
                    f"({len(lines)} found, {limit} allowed)"
                )
    for (relative, (scope, kind)), limit in sorted(allowed.items()):
        found = len(counted.get(relative, {}).get((scope, kind), []))
        if found < limit:
            stale.append(
                f"{relative} in {scope}: {kind} ({limit} allowed, {found} found)"
            )
    return violations, stale
