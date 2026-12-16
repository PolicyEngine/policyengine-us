"""Formulas must not write in place into arrays read from other variables.

policyengine-core returns the cached array itself from ``tax_unit("x",
period)``, ``tax_unit.members("x", period)`` and ``simulation.calculate``,
and ``add(entity, period, sources)`` returns that same array when
``sources`` holds a single same-entity variable. Writing into it (``x += y``,
``x[mask] = y``, ``np.place(x, ...)``, ``out=x``) changes variable ``x``'s
cached value for every later reader in the simulation, and in a branch it
changes the branch's copy. Build a new array instead: ``x = x + y``,
``x = where(mask, y, x)``.

This static scan follows possible aliases through branches, loops and
exceptional exits. It treats operations that can share memory as views
even if a particular dtype or layout would force a copy. It cannot trace
aliases through arbitrary containers or helper calls. Nested functions
see the bindings available at their definition.
"""

import ast
from pathlib import Path

import numpy as np
import pytest

from policyengine_us.model_api import REPO

SCANNED_ROOTS = [REPO / "variables", REPO / "reforms", REPO / "tools"]

# Names formulas use for entities: calling one returns a cached array.
ENTITY_NAMES = {
    "person",
    "tax_unit",
    "spm_unit",
    "household",
    "family",
    "marital_unit",
}
# Attributes that hold a population itself. Calling a population returns the
# cached array; calling a projection such as person.tax_unit builds a new one.
POPULATION_ATTRIBUTES = {"members", "person", "reference_entity"}
# Methods that return the cached array itself.
CACHED_ARRAY_METHODS = {"calculate"} | POPULATION_ATTRIBUTES
# Methods and functions that return a view of their input.
VIEW_METHODS = {"view", "reshape", "ravel", "squeeze", "transpose"}
VIEW_FUNCTIONS = {
    "asarray",
    "asanyarray",
    "ascontiguousarray",
    "atleast_1d",
    "ravel",
    "reshape",
    "squeeze",
    "transpose",
}
VIEW_ATTRIBUTES = {"T", "values", "flat", "real"}
# Builtins that take a string first argument but never return a cached array.
NOT_ENTITIES = {"float", "int", "str", "bool", "print", "getattr", "Path"}
# Methods that write into the array they are called on.
IN_PLACE_METHODS = {
    "fill",
    "sort",
    "resize",
    "itemset",
    "put",
    "partition",
    "setfield",
}
# numpy functions that write into their first argument.
IN_PLACE_FUNCTIONS = {
    "place",
    "putmask",
    "copyto",
    "put",
    "put_along_axis",
    "fill_diagonal",
}


# Each name can have several possible bindings after a branch. A binding is
# a NumPy function name or one of the special values below.
EMPTY = frozenset()
ARRAY = frozenset({"<cached>"})
ENTITY = frozenset({"<entity>"})
CORE_ADD = frozenset({"<add>"})
NUMPY = frozenset({"<numpy>"})
MODEL_NAMES = {
    "np": NUMPY,
    "numpy": NUMPY,
    "min_": frozenset({"minimum"}),
    "max_": frozenset({"maximum"}),
    "add": CORE_ADD,
    **{name: ENTITY for name in ENTITY_NAMES},
    **{
        name: frozenset({name})
        for name in VIEW_FUNCTIONS | IN_PLACE_FUNCTIONS | {"array", "clip"}
    },
}
# Only inspect NumPy itself. Never resolve a call by importing scanned code.
OUTPUTS = {
    name: (func.nin, func.nout)
    for name, func in vars(np).items()
    if isinstance(func, np.ufunc)
}
OUTPUTS["clip"] = (3, 1)


def _is_string(node) -> bool:
    return isinstance(node, ast.Constant) and isinstance(node.value, str)


def _function_name(func) -> str:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def _join(*states):
    """Merge reachable paths. None denotes no path to this point."""
    merged = None
    for state in states:
        if state is None:
            continue
        if merged is None:
            merged = state.copy()
        else:
            for name, kinds in state.items():
                merged[name] = merged.get(name, EMPTY) | kinds
    return merged


def _record(exits, kind, state):
    exits[kind] = _join(exits.get(kind), state)


def _argument(call, position, keyword):
    if len(call.args) > position:
        return call.args[position]
    return next((k.value for k in call.keywords if k.arg == keyword), None)


def _basic_slice(index):
    # A slice, ellipsis or new axis preserves storage. Fancy indexing copies.
    items = index.elts if isinstance(index, ast.Tuple) else [index]
    has_slice = False
    for item in items:
        if isinstance(item, ast.Constant) and type(item.value) is int:
            continue
        if not (
            isinstance(item, ast.Slice)
            or (isinstance(item, ast.Constant) and item.value in (None, Ellipsis))
            or (isinstance(item, ast.Attribute) and item.attr == "newaxis")
        ):
            return False
        has_slice = True
    return has_slice


def _import_names(statement, state):
    module = getattr(statement, "module", None) or ""
    for alias in statement.names:
        name = alias.asname or alias.name.split(".")[0]
        if module == "numpy":
            state[name] = frozenset({alias.name})
        elif module.split(".")[0] in ("policyengine_us", "policyengine_core"):
            # add, min_ and max_ mean the same from any PolicyEngine module.
            state[name] = MODEL_NAMES.get(alias.name, EMPTY)
        elif isinstance(statement, ast.Import) and (
            alias.name == "numpy" or (name == "numpy" and not alias.asname)
        ):
            state[name] = NUMPY  # "import numpy.linalg" binds numpy too.
        elif name != "*":
            state.pop(name, None)


def _byteswaps_in_place(call) -> bool:
    """x.byteswap() returns a copy unless asked to swap in place."""
    flags = list(call.args[:1]) + [
        keyword.value for keyword in call.keywords if keyword.arg == "inplace"
    ]
    return any(
        not (isinstance(flag, ast.Constant) and not flag.value) for flag in flags
    )


def _target_names(target):
    if isinstance(target, ast.Name):
        return [target.id]
    if isinstance(target, (ast.Tuple, ast.List, ast.Starred)):
        elements = target.elts if hasattr(target, "elts") else [target.value]
        return [name for element in elements for name in _target_names(element)]
    return []


def _function_state(function, state):
    local = state.copy()
    # Stores anywhere in a nested function make a name local, even when
    # the assignment is conditional. Ignore stores in deeper scopes.
    if any(value & ARRAY for value in state.values()):
        pending = (
            [function.body] if isinstance(function, ast.Lambda) else list(function.body)
        )
        stores, nonlocals = set(), set()
        while pending:
            node = pending.pop()
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                stores.add(node.name)
            elif isinstance(node, (ast.Lambda, ast.comprehension)):
                continue
            elif isinstance(node, ast.Nonlocal):
                nonlocals.update(node.names)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                stores.add(node.id)
            else:
                pending.extend(ast.iter_child_nodes(node))
        for name in stores - nonlocals:
            local.pop(name, None)
    args = function.args
    positional = args.posonlyargs + args.args
    for arg in [*positional, *args.kwonlyargs, args.vararg, args.kwarg]:
        if arg is not None:
            local.pop(arg.arg, None)
            if arg.arg in ENTITY_NAMES:
                local[arg.arg] = ENTITY
    if getattr(function, "name", "").startswith("formula") and positional:
        local[positional[0].arg] = ENTITY
    return local


class _Scanner:
    def __init__(self, findings, function):
        self.findings = findings
        self.function = function
        self.exits = {}

    def report(self, array, node, how):
        self.findings.add((node.lineno, self.function, ast.unparse(array), how))

    def expr(self, node, state):
        """Check writes while resolving the possible bindings of an expression."""
        if node is None:
            return EMPTY
        if isinstance(node, ast.Name):
            return state.get(node.id, EMPTY)
        if isinstance(node, ast.NamedExpr):
            value = self.expr(node.value, state)
            state[node.target.id] = value
            if ast.Raise in self.exits:
                # The rest of the statement can raise after this binding.
                _record(self.exits, ast.Raise, state)
            return value
        if isinstance(node, ast.IfExp):
            self.expr(node.test, state)
            other = state.copy()
            value = self.expr(node.body, state) | self.expr(node.orelse, other)
            state.update(_join(state, other))
            return value
        if isinstance(node, (ast.BoolOp, ast.Compare)):
            if isinstance(node, ast.BoolOp):
                values, always = node.values, 1
            else:
                values, always = [node.left, *node.comparators], 2
            result = EMPTY
            for i, item in enumerate(values):
                skipped = state.copy()
                result |= self.expr(item, state)
                if i >= always:
                    # Earlier values can settle the result before this one runs.
                    state.update(_join(state, skipped))
            # "and" and "or" return one of their values; a comparison is new.
            return result if isinstance(node, ast.BoolOp) else EMPTY
        if isinstance(node, ast.Lambda):
            self.expr(node.body, _function_state(node, state))
            return EMPTY
        if isinstance(
            node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
        ):
            walrus = [n.target.id for n in ast.walk(node) if type(n) is ast.NamedExpr]
            while True:
                local = state.copy()
                for generator in node.generators:
                    self.expr(generator.iter, local)
                    self.target(generator.target, local)
                    for condition in generator.ifs:
                        self.expr(condition, local)
                if isinstance(node, ast.DictComp):
                    self.expr(node.key, local)
                    self.expr(node.value, local)
                else:
                    self.expr(node.elt, local)
                # := binds in the function around the comprehension, where a
                # later item can read it.
                bound = _join(state, {n: local.get(n, EMPTY) for n in walrus})
                if bound == state:
                    return EMPTY
                state.update(bound)
        if isinstance(node, ast.Subscript):
            base = self.expr(node.value, state)
            self.expr(node.slice, state)
            if isinstance(node.value, ast.Attribute) and (
                node.value.attr == "populations"
            ):
                return ENTITY  # simulation.populations["person"]
            return base & ARRAY if _basic_slice(node.slice) else EMPTY
        if isinstance(node, ast.Attribute):
            base = self.expr(node.value, state)
            if base & NUMPY:
                return frozenset({node.attr})
            if node.attr in POPULATION_ATTRIBUTES:
                return ENTITY
            if node.attr in VIEW_ATTRIBUTES:
                return base & ARRAY
            return EMPTY
        if isinstance(node, ast.Call):
            return self.call(node, state)
        for child in ast.iter_child_nodes(node):
            self.expr(child, state)
        return EMPTY

    def call(self, node, state):
        func = node.func
        method = isinstance(func, ast.Attribute)
        receiver = self.expr(func.value, state) if method else EMPTY
        if method:
            names = frozenset({func.attr}) if receiver & NUMPY else EMPTY
        else:
            names = self.expr(func, state)
        args = [self.expr(arg, state) for arg in node.args]
        for keyword in node.keywords:
            if keyword.arg == "out":
                out = keyword.value
                for output in out.elts if isinstance(out, ast.Tuple) else [out]:
                    if self.expr(output, state) & ARRAY:
                        self.report(output, node, "out=")
            else:
                self.expr(keyword.value, state)

        if receiver & ARRAY and (
            func.attr in IN_PLACE_METHODS
            or (func.attr == "byteswap" and _byteswaps_in_place(node))
        ):
            self.report(func.value, node, f".{func.attr}()")
        if (
            args
            and args[0] & ARRAY
            and (
                names & IN_PLACE_FUNCTIONS
                or (method and func.attr == "at" and receiver & OUTPUTS.keys())
            )
        ):
            self.report(node.args[0], node, f"{_function_name(func)}()")

        # A bound clip omits the array argument. A ufunc may have more
        # than one output, and all inputs come before the first output.
        signatures = [OUTPUTS[name] for name in names if name in OUTPUTS]
        if receiver & ARRAY and func.attr == "clip":
            signatures.append((2, 1))
        for nin, nout in signatures:
            for i in range(nin, min(nin + nout, len(args))):
                if args[i] & ARRAY:
                    self.report(node.args[i], node, "positional out")

        copy = next((kw.value for kw in node.keywords if kw.arg == "copy"), None)
        if (
            args
            and args[0] & ARRAY
            and "nan_to_num" in names
            and isinstance(copy, ast.Constant)
            and copy.value is False
        ):
            self.report(node.args[0], node, "nan_to_num()")
        if not (isinstance(copy, ast.Constant) and copy.value is True):
            if receiver & ARRAY and func.attr in VIEW_METHODS:
                return ARRAY
            if args and names & VIEW_FUNCTIONS:
                return args[0] & ARRAY
            # Unlike asarray, array and astype copy by default.
            if isinstance(copy, ast.Constant) and copy.value is False:
                if receiver & ARRAY and func.attr == "astype":
                    return ARRAY
                if args and "array" in names:
                    return args[0] & ARRAY

        if names & CORE_ADD:
            variables = _argument(node, 2, "variables")
            # A parameter list can hold just one same-entity variable.
            if variables is not None and not (
                isinstance(variables, (ast.List, ast.Tuple)) and len(variables.elts) > 1
            ):
                return ARRAY
        if method:
            # Projections such as person.tax_unit("x", period) make new arrays.
            if func.attr == "get_array" or (
                func.attr in CACHED_ARRAY_METHODS and (args or node.keywords)
            ):
                return ARRAY
        elif isinstance(func, ast.Name) and _argument(node, 1, "period") is not None:
            if names & ENTITY or (
                args
                and _is_string(node.args[0])
                and func.id not in NOT_ENTITIES
                and not names
            ):
                return ARRAY
        return EMPTY

    def target(self, target, state, value=EMPTY, *, augmented=False):
        if isinstance(target, ast.Subscript):
            if self.expr(target.value, state) & ARRAY:
                how = (
                    "augmented subscript assignment"
                    if augmented
                    else "subscript assignment"
                )
                self.report(target.value, target, how)
            self.expr(target.slice, state)
        elif augmented:
            if self.expr(target, state) & ARRAY:
                self.report(target, target, "augmented assignment")
        else:
            for name in _target_names(target):
                state[name] = value

    def assignments(self, target, value, state):
        # Read the whole RHS before rebinding any name (including swaps).
        if (
            isinstance(target, (ast.Tuple, ast.List))
            and isinstance(value, (ast.Tuple, ast.List))
            and len(target.elts) == len(value.elts)
        ):
            for part, item in zip(target.elts, value.elts):
                yield from self.assignments(part, item, state)
        else:
            yield target, self.expr(value, state)

    def loop(self, statement, state, exits):
        if not isinstance(statement, ast.While):
            self.expr(statement.iter, state)
        # The loop head only gains bindings, drawn from a finite set of
        # names and sources in this file. Keep the zero-iteration path.
        jumps = {ast.Raise: None} if ast.Raise in exits else {}
        while True:
            body = state.copy()
            if isinstance(statement, ast.While):
                self.expr(statement.test, body)
            else:
                self.target(statement.target, body)
            end = self.walk(statement.body, body, jumps)
            head = _join(state, end, jumps.get(ast.Continue))
            if head == state:
                break
            state = head
        for kind in (ast.Raise, ast.Return):
            if jumps.get(kind) is not None:
                _record(exits, kind, jumps[kind])
        if isinstance(statement, ast.While):
            self.expr(statement.test, state)
        return _join(self.walk(statement.orelse, state, exits), jumps.get(ast.Break))

    def try_block(self, statement, state, exits):
        # Any statement in the try can raise before rebinding its target.
        jumps = {ast.Raise: None}
        end = self.walk(statement.body, state, jumps)
        raised = jumps[ast.Raise]
        normal = self.walk(statement.orelse, end, jumps)
        for handler in statement.handlers:
            caught = raised.copy()
            if handler.name:
                caught.pop(handler.name, None)
            handled = self.walk(handler.body, caught, jumps)
            normal = _join(normal, handled)
        # Run finally separately for normal and abrupt exits. A returned
        # alias is visible in finally but cannot reach the next statement.
        for kind, path in jumps.items():
            after = self.walk(statement.finalbody, path, exits)
            if after is not None:
                _record(exits, kind, after)
        return self.walk(statement.finalbody, normal, exits)

    def match(self, statement, state, exits):
        subject = self.expr(statement.subject, state)
        after = None
        for case in statement.cases:
            branch = state.copy()
            for pattern in ast.walk(case.pattern):
                if isinstance(pattern, (ast.MatchAs, ast.MatchStar)) and pattern.name:
                    branch[pattern.name] = subject if pattern is case.pattern else EMPTY
            self.expr(case.guard, branch)
            after = _join(after, self.walk(case.body, branch, exits))
            if (
                isinstance(case.pattern, ast.MatchAs)
                and case.pattern.pattern is None
                and case.guard is None
            ):
                return after  # An unguarded capture always matches.
        return _join(after, state)

    def walk(self, statements, state, exits):
        """Return the normal fallthrough state, collecting other exits by kind."""
        if state is None:
            return None
        state = state.copy()
        for statement in statements:
            if state is None:
                break
            self.exits = exits
            if ast.Raise in exits:
                _record(exits, ast.Raise, state)
            if isinstance(statement, (ast.Import, ast.ImportFrom)):
                _import_names(statement, state)
            elif isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
                state.pop(statement.name, None)
                local = _function_state(statement, state)
                _Scanner(self.findings, statement.name).walk(statement.body, local, {})
            elif isinstance(statement, ast.ClassDef):
                state.pop(statement.name, None)
                self.walk(statement.body, state, {})
            elif isinstance(statement, ast.If):
                self.expr(statement.test, state)
                state = _join(
                    self.walk(statement.body, state, exits),
                    self.walk(statement.orelse, state, exits),
                )
            elif isinstance(statement, (ast.For, ast.AsyncFor, ast.While)):
                state = self.loop(statement, state, exits)
            elif isinstance(statement, (ast.With, ast.AsyncWith)):
                for item in statement.items:
                    self.expr(item.context_expr, state)
                    self.target(item.optional_vars, state)
                state = self.walk(statement.body, state, exits)
            elif isinstance(statement, (ast.Try, ast.TryStar)):
                state = self.try_block(statement, state, exits)
            elif isinstance(statement, ast.Match):
                state = self.match(statement, state, exits)
            elif isinstance(statement, ast.Assign):
                if len(statement.targets) == 1:
                    bindings = list(
                        self.assignments(statement.targets[0], statement.value, state)
                    )
                else:
                    value = self.expr(statement.value, state)
                    bindings = [(target, value) for target in statement.targets]
                for target, value in bindings:
                    self.target(target, state, value)
            elif isinstance(statement, ast.AnnAssign):
                if statement.value is not None:
                    self.target(
                        statement.target, state, self.expr(statement.value, state)
                    )
            elif isinstance(statement, ast.AugAssign):
                self.expr(statement.value, state)
                self.target(statement.target, state, augmented=True)
            else:
                self.expr(statement, state)
                if isinstance(
                    statement, (ast.Return, ast.Raise, ast.Break, ast.Continue)
                ):
                    _record(exits, type(statement), state)
                    return None
        return state


def find_in_place_writes(tree: ast.AST):
    """Return (line, function, array, how) for each in-place write found."""
    findings = set()
    _Scanner(findings, "<module>").walk(tree.body, MODEL_NAMES, {})
    return sorted(findings)


def scan(roots=SCANNED_ROOTS):
    violations = []
    for root in roots:
        for path in sorted(Path(root).rglob("*.py")):
            tree = ast.parse(path.read_text(), filename=str(path))
            for line, function, name, how in find_in_place_writes(tree):
                violations.append(
                    f"{path.relative_to(REPO.parent)}:{line} in {function}(): "
                    f"`{name}` ({how})"
                )
    return violations


def test_formulas_do_not_write_into_cached_arrays():
    violations = scan()
    assert not violations, (
        "These formulas write in place into an array read from another "
        "variable, which changes that variable's cached value for every "
        "later reader. Build a new array instead (x = x + y, "
        "x = where(mask, y, x)):\n" + "\n".join(violations)
    )


def _found(source: str):
    return [
        (name, how)
        for _, _, name, how in find_in_place_writes(ast.parse(source.strip()))
    ]


def test_scan_finds_in_place_writes():
    assert sorted(
        _found(
            """
def formula(tax_unit, period, parameters):
    agi = tax_unit("adjusted_gross_income", period)
    agi += 1
    person = tax_unit.members
    age = person("age", period)
    age[age > 5] = 0
    income = tax_unit.members("employment_income", period)
    income *= 2
    single = add(tax_unit, period, ["eitc"])
    single -= 1
    sources = add(tax_unit, period, p.sources)
    sources += 1
    alias = tax_unit("x", period) if parameters else tax_unit("y", period)
    view = alias.reshape(-1)
    np.place(view, view > 0, 0)
    a, b = tax_unit("a", period), tax_unit("b", period)
    np.minimum(a, 0, out=a)
    b.fill(0)
    c = simulation.calculate("c", period)
    np.add.at(c, [0], 1)
    d = tax_unit("d", period)
    d.reshape(-1)[:] += 1
    np.copyto(d[:], 0)
    np.add(d, 1, out=d[:])
    d.flat[0] = 1
    d.byteswap(inplace=True)
    for name in names:
        e = tax_unit(name, period)
        e[e > 0] = 0
    f = person.spm_unit.members(name, period)
    f += 1
"""
        )
    ) == [
        ("a", "out="),
        ("age", "subscript assignment"),
        ("agi", "augmented assignment"),
        ("b", ".fill()"),
        ("c", "at()"),
        ("d", ".byteswap()"),
        ("d.flat", "subscript assignment"),
        ("d.reshape(-1)", "augmented subscript assignment"),
        ("d[:]", "copyto()"),
        ("d[:]", "out="),
        ("e", "subscript assignment"),
        ("f", "augmented assignment"),
        ("income", "augmented assignment"),
        ("single", "augmented assignment"),
        ("sources", "augmented assignment"),
        ("view", "place()"),
    ]


def test_scan_follows_every_path_through_branches_and_loops():
    assert sorted(
        _found(
            """
def formula(tax_unit, period, parameters):
    optional_copy = tax_unit("x", period)
    if parameters.copy:
        optional_copy = optional_copy.copy()
    optional_copy += 1
    either = tax_unit("x", period)
    if parameters.cached:
        either = tax_unit("y", period)
    else:
        either = np.zeros(3)
    either += 1
    loop = np.zeros(3)
    for _ in range(3):
        loop += 1
        loop = tax_unit("x", period)
    caught = np.zeros(3)
    try:
        caught = tax_unit("x", period)
    except KeyError:
        pass
    caught[0] = 1
"""
        )
    ) == [
        ("caught", "subscript assignment"),
        ("either", "augmented assignment"),
        ("loop", "augmented assignment"),
        ("optional_copy", "augmented assignment"),
    ]


def test_scan_ignores_new_arrays():
    assert (
        _found(
            """
def formula(tax_unit, period, parameters):
    agi = tax_unit("adjusted_gross_income", period)
    agi = agi + 1
    agi += 1
    projected = person.tax_unit("adjusted_gross_income", period)
    projected += 1
    total = add(tax_unit, period, ["a", "b"])
    total += 1
    copied = tax_unit("x", period).copy()
    copied[copied > 0] = 0
    zip_code = pd.Series("", index=index, dtype=object)
    zip_code[mask] = "123"
    limit = float("inf")
    limit -= 1
    for value in tax_unit("x", period):
        value += 1
    rebound = tax_unit("x", period)
    if parameters:
        rebound = rebound.copy()
        np.place(rebound, rebound > 0, 0)
    other = new_array()
    other.put([0], rebound)
    swapped = tax_unit("x", period)
    swapped = swapped.byteswap()
    swapped += 1
    both = tax_unit("x", period)
    if parameters:
        both = both.copy()
    else:
        both = both + 0
    both += 1
"""
        )
        == []
    )


@pytest.mark.parametrize(
    "call",
    [
        "min_(x, 0, x)",
        "np.add(x, 1, x)",
        "np.negative(x, x)",
        "np.modf(x, None, x)",
        "x.clip(2, None, x)",
        "np.clip(x, 2, None, x)",
        "xp.multiply(2, x, x)",
        "neg(x, x)",
        "neg(x, out=(x,))",
    ],
)
def test_scan_checks_numpy_outputs(call):
    assert [
        name
        for name, _ in _found(f"""
import numpy as xp
from numpy import negative as neg
def formula(person, period):
    x = person("x", period)
    {call}
""")
    ] == ["x"]


def test_scan_distinguishes_inputs_and_unrelated_functions():
    assert not _found("""
from other import negative, asarray
def formula(person, period):
    import numpy as np
    x = person("x", period)
    y = np.add(1, x)
    min_(0, x)
    np.clip(y, 0, x)
    x.clip(0, x)
    np.add(x, 1, y)
    other.add(x, 1, x).fill(0)
    negative(x, x)
    other.reshape(x, -1).fill(0)
    asarray(x).fill(0)
    y.fill(0)
    np = other
    np.add(x, 1, x)
""")


@pytest.mark.parametrize("header", ["for i in items", "while condition"])
def test_scan_follows_loop_aliases_until_stable(header):
    assert _found(f"""
def formula(person, period):
    x = person("x", period)
    a = b = np.zeros(2)
    {header}:
        a.fill(0)
        a = b
        b = x
        x = x.copy()
    x.fill(0)
""") == [("a", ".fill()"), ("x", ".fill()")]


def test_scan_tracks_exits_from_try():
    assert _found("""
def formula(person, period):
    x = person("x", period)
    caught = x.copy()
    try:
        caught = x
        if failed:
            raise ValueError()
        caught = x.copy()
    except ValueError:
        caught.fill(0)
    else:
        caught.fill(0)
    result = x.copy()
    try:
        if done:
            result = x
            return result
        result = x.copy()
    finally:
        result.fill(0)
    result[0] = 0
""") == [("caught", ".fill()"), ("result", ".fill()")]


def test_scan_tracks_captured_and_rebound_names():
    assert _found("""
def formula(person, period):
    if (x := person("x", period)) is not None:
        x[0]: float = 0
    def write():
        x[0] = 0
    def shadow(x):
        x.fill(0)
    def local():
        if flag:
            x = np.zeros(2)
        else:
            return
        x.fill(0)
    [x.fill(0) for x in copies]
    match x:
        case alias:
            alias.fill(0)
    match np.zeros(2):
        case x:
            x.fill(0)
    x.fill(0)
    if (alias := x.copy()) is not None:
        alias.fill(0)
""") == [
        ("x", "subscript assignment"),
        ("x", "subscript assignment"),
        ("alias", ".fill()"),
    ]


@pytest.mark.parametrize(
    "expression",
    [
        "flag and (x := x.copy())",
        "flag or (x := x.copy())",
        "0 < flag < (x := x.copy())",
    ],
)
def test_scan_keeps_a_name_that_may_not_be_rebound(expression):
    assert _found(f"""
def formula(person, period):
    x = person("x", period)
    {expression}
    x.fill(0)
""") == [("x", ".fill()")]


def test_scan_follows_values_out_of_expressions():
    assert _found("""
def formula(person, period):
    x = person("x", period)
    a = flag and x
    a.fill(0)
    b = None or x
    b.fill(0)
    c = d = np.zeros(2)
    [(c := d, d := x) for _ in items]
    c.fill(0)
    e = np.zeros(2)
    try:
        check(e := x)
    except ValueError:
        e.fill(0)
    0 < (x := x.copy()).sum()
    x.fill(0)
""") == [("a", ".fill()"), ("b", ".fill()"), ("c", ".fill()"), ("e", ".fill()")]


def test_scan_recognizes_imported_names():
    assert _found("""
import numpy.linalg
from policyengine_core.commons.formulas import add as total, min_ as least
def formula(person, period):
    x = total(person, period, ["x"])
    x.fill(0)
    least(x, 0, x)
    numpy.place(x, mask, 0)
""") == [("x", ".fill()"), ("x", "positional out"), ("x", "place()")]


def test_scan_checks_nan_to_num():
    assert _found("""
def formula(person, period):
    x = person("x", period)
    np.nan_to_num(x).fill(0)
    np.nan_to_num(x, copy=True)
    np.nan_to_num(x, copy=False)
""") == [("x", "nan_to_num()")]


def test_scan_tells_populations_from_projections():
    assert _found("""
def helper(population, variable, period):
    tax_unit = population.members.tax_unit.reference_entity
    a = tax_unit(variable, period)
    a.fill(0)
    unit = simulation.populations["spm_unit"]
    b = unit(variable, period)
    b.fill(0)
    c = simulation.person(variable, period)
    c.fill(0)
    household = population.household
    projected = household(variable, period)
    projected.fill(0)
""") == [("a", ".fill()"), ("b", ".fill()"), ("c", ".fill()")]


def test_scan_accepts_keyword_arguments_to_cached_reads():
    assert _found("""
def formula(person, period):
    x = person(name, period=period)
    y = add(person, period, variables=["y"])
    z = add(person, period=period, variables=p.sources)
    total = add(person, period=period, variables=["x", "y"])
    x.fill(0)
    y.fill(0)
    z.fill(0)
    total.fill(0)
""") == [("x", ".fill()"), ("y", ".fill()"), ("z", ".fill()")]


@pytest.mark.parametrize(
    "expression",
    [
        "x[:, None]",
        "x[...]",
        "x.real[:]",
        "np.ravel(x)",
        "np.reshape(x, -1)",
        "np.atleast_1d(x)",
        "np.ascontiguousarray(x)",
        "np.array(x, copy=False)",
        "x.astype(x.dtype, copy=False)",
    ],
)
def test_scan_tracks_possible_views(expression):
    assert _found(f"""
def formula(person, period):
    x = person("x", period)
    view = {expression}
    view.fill(0)
""") == [("view", ".fill()")]


def test_scan_ignores_copies():
    assert not _found("""
def formula(person, period):
    x = person("x", period)
    x[mask].fill(0)
    x[[0, 1]].fill(0)
    x.flatten().fill(0)
    x.astype(x.dtype).fill(0)
    np.array(x).fill(0)
    np.array(x, copy=True).fill(0)
    np.asarray(x, copy=True).fill(0)
    np.zeros_like(x).fill(0)
""")


def test_numpy_views_can_share_storage():
    x = np.arange(3.0)
    for view in (
        x[:, None],
        x[...],
        x.real[:],
        np.ravel(x),
        np.reshape(x, -1),
        np.atleast_1d(x),
        np.ascontiguousarray(x),
        np.array(x, copy=False),
        x.astype(x.dtype, copy=False),
    ):
        assert np.shares_memory(x, view)
    assert not np.shares_memory(x, np.array(x))
    assert not np.shares_memory(x, x.astype(x.dtype))
