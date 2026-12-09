"""Uprate dollar inputs by per-capita growth rather than aggregate growth.

Household weights grow with total population
(``calibration.gov.census.populations.total``). A dollar input that also
grows with a national total, such as a CBO income projection or an IRS
Statistics of Income series, would count population growth twice: once in
the amount and once in the weight. Dividing each national total by
population makes the weighted total of the input track the national total.

For every national total that a variable uprates by, this module adds a
sibling parameter holding the total divided by population
(``<path>_per_capita``) and points the variable at it. Series that are
already per-person rates or price indices (CMS per-capita spending, CMS
premiums per enrollee, CPI-U) are left alone, as is the population series
that uprates the weights.

Parameters can follow a per-capita series too: a parameter whose ``uprating``
metadata names ``<national total>_per_capita`` gets that sibling built before
parameter uprating runs. Income thresholds projected this way keep pace with
the incomes they are compared against.

A series in a national-total family that is not a total, such as a head count
or an average benefit kept for scoring, sets ``national_total: false`` in its
metadata. It is never divided by population, and nothing may uprate by it:

- building the system rejects a parameter whose ``uprating`` names it, read as
  core reads the reference, so a relative reference or ``self`` counts too.
  The check runs in the build, as parameter uprating does, so it does not see
  ``uprating`` metadata a reform sets later;
- registering a variable that uprates by it raises, during the build or after
  it, as when a reform is applied to a running simulation
  (``CountryTaxBenefitSystem.load_variable``);
- calculating a variable that uprates by it raises, however it was registered
  or its ``uprating`` set, including on a core ``Reform`` instance, which
  registers variables through core's own loader, and on core's own
  simulation classes, such as the ones core's ``SimulationBuilder`` and the
  YAML test runner build (``ScoringOnlyUpratingCheck`` and
  ``_install_scoring_only_uprating_check`` in ``system.py``). The check runs
  as ``_calculate`` starts, so a holder or macro-cache read inside it is
  checked; a result core's fast cache already holds is returned by
  ``calculate`` before ``_calculate`` runs, unchecked;
- storing long-term care insurance income raises before anything is written
  when the variable uprates by it, since storing it uprates later months
  outside a calculation (``_check_ltci_uprating_before_writing``);
- building the system, or rebuilding it after a reform, rejects a variable
  or dataset column that uprates by a national total whose per-capita sibling
  carries the marker, or by a series derived from a total that, or whose
  per-capita sibling, carries the marker, before the refresh replaces that
  sibling or divides a marked total by population;
- deriving a reform system from a default system whose built per-capita
  sibling has since been marked itself raises (``derive_reform_system``),
  since derivation removes or restores that sibling before the check; a
  marker on its total, or on a node above, stays in the copy, and the
  rebuild checks it against what the reformed system uprates by;
- a reform applied after the build that the check rejects
  (``ScoringOnlyUpratingError``) gives a simulation that borrowed its tree
  the policy before the reform back, and otherwise leaves the policy marked
  rejected, so that every later calculation raises
  (``ScoringOnlyUpratingCheck.apply_reform``);
- and dataset extension rejects a column that uprates by it, or by a
  national total whose per-capita sibling is marked.
"""

import math

from policyengine_core.parameters import Parameter
from policyengine_core.parameters.operations.get_parameter import get_parameter
from policyengine_core.parameters.operations.uprate_parameters import (
    get_parameter_paths,
    get_scoped_uprating_dependency_names,
)

POPULATION_PATH = "calibration.gov.census.populations.total"
# Families of national totals. A path elsewhere under ``calibration`` may be a
# state total or a head count, where national population is the wrong
# denominator, so those are rejected rather than guessed at.
NATIONAL_TOTAL_PREFIXES = (
    "calibration.gov.cbo.",
    "calibration.gov.irs.soi.",
)
CALIBRATION_PREFIX = "calibration."
# Fragments that mark a per-person rate when they appear in a path's last
# segment: spending per capita, or premiums per enrollee. Such a series already
# divides by the people it covers, so it is neither a national total nor
# divided again. A marker in an ancestor segment (a folder of estimates) does
# not make the series under it a rate.
PER_PERSON_MARKERS = ("per_capita", "per_enrollee")
PER_CAPITA_SUFFIX = "_per_capita"
DERIVED_FROM = "derived_from"
# Metadata key. ``false`` marks a series that is not a national total although
# its path is in a national-total family: a count, an average or a flow kept
# for scoring. It may sit on the series or on any node above it.
NATIONAL_TOTAL_MARKER = "national_total"


def _is_per_person_rate(path: str) -> bool:
    name = path.rpartition(".")[2]
    return any(marker in name for marker in PER_PERSON_MARKERS)


def is_national_total_path(path: str | None, parameters=None) -> bool:
    """Whether an uprating parameter path names a national total.

    The path's family decides, except that, given the parameter tree, a series
    marked ``national_total: false`` is not one (``is_scoring_only_path``).
    Callers that build or read per-capita series pass the tree.
    """
    if not path:
        return False
    if not path.startswith(NATIONAL_TOTAL_PREFIXES) or _is_per_person_rate(path):
        return False
    return parameters is None or not is_scoring_only_path(parameters, path)


def per_capita_path(path: str) -> str:
    return path + PER_CAPITA_SUFFIX


def _carries_marker(node) -> bool:
    metadata = getattr(node, "metadata", None) or {}
    return metadata.get(NATIONAL_TOTAL_MARKER) is False


def _marked_not_national_total(parameters, path: str) -> bool:
    """Whether the series at ``path``, or any node above it, carries the
    marker. A segment such as ``amounts[0]`` steps through a scale to its
    bracket, as core's ``get_parameter`` does, and both are checked."""
    node = parameters
    for part in path.split("."):
        name, _, index = part.partition("[")
        node = getattr(node, "children", {}).get(name)
        if node is not None and index:
            if _carries_marker(node):
                return True
            brackets = getattr(node, "brackets", None) or []
            try:
                node = brackets[int(index.removesuffix("]"))]
            except (ValueError, IndexError):
                node = None
        if node is None:
            return False
        if _carries_marker(node):
            return True
    return False


def is_scoring_only_path(parameters, path: str | None) -> bool:
    """Whether ``path`` names a series marked ``national_total: false``, or
    the ``_per_capita`` sibling such a series would have.

    The marker counts on the series or on any node above it, such as the file
    that holds it, so the answer does not depend on metadata propagation.
    """
    if not path:
        return False
    if _marked_not_national_total(parameters, path):
        return True
    return path.endswith(PER_CAPITA_SUFFIX) and _marked_not_national_total(
        parameters, path[: -len(PER_CAPITA_SUFFIX)]
    )


class ScoringOnlyUpratingError(ValueError):
    """Something uprates, or would uprate, by a series marked
    ``national_total: false``."""


def carries_marker_itself(parameters, path: str) -> bool:
    """Whether the node at ``path`` itself carries ``national_total: false``,
    whatever the nodes above it carry."""
    return _carries_marker(_find(parameters, path))


def check_no_scoring_only_uprating(parameters, uses: dict) -> None:
    """Raise if anything in ``uses`` uprates by a scoring-only series.

    ``uses`` maps each user (a variable, parameter or dataset column, named
    for the message) to the path it uprates by.
    """
    marked = {
        path for path in set(uses.values()) if is_scoring_only_path(parameters, path)
    }
    if not marked:
        return
    offenders = "; ".join(
        f"{user} uprates by {uses[user]}"
        for user in sorted(uses)
        if uses[user] in marked
    )
    raise ScoringOnlyUpratingError(
        f"{offenders}. A series marked '{NATIONAL_TOTAL_MARKER}: false' is a "
        "count, an average or a flow kept for scoring, not a national total: "
        "nothing may uprate by it, and it is never divided by population."
    )


def _is_unclassified_calibration_path(path: str | None) -> bool:
    """A ``calibration`` path this module cannot classify: not a national
    total, not already a per-person rate, not the population series."""
    if not path or not path.startswith(CALIBRATION_PREFIX):
        return False
    return not (
        is_national_total_path(path)
        or _is_per_person_rate(path)
        or path == POPULATION_PATH
    )


def _find(parameters, path: str):
    node = parameters
    for part in path.split("."):
        node = getattr(node, "children", {}).get(part)
        if node is None:
            return None
    return node


def _per_capita_values(total: Parameter, population: Parameter) -> dict[str, float]:
    """Total divided by population at every instant either series changes.

    Instants are limited to the span the total covers. After its last value
    the total is flat only because the projection ends, so the per-capita
    series is held flat there too and amounts per record stop changing.
    """
    total_instants = [entry.instant_str for entry in total.values_list]
    first, last = min(total_instants), max(total_instants)
    instants = set(total_instants) | {
        entry.instant_str
        for entry in population.values_list
        if first <= entry.instant_str <= last
    }
    values = {}
    for instant_str in sorted(instants):
        total_value = total(instant_str)
        population_value = population(instant_str)
        if total_value is None or not population_value:
            continue
        values[instant_str] = total_value / population_value
    return values


def _add_per_capita_parameter(parameters, path: str) -> None:
    total = _find(parameters, path)
    population = _find(parameters, POPULATION_PATH)
    if total is None or population is None:
        raise ValueError(
            f"Cannot build {per_capita_path(path)}: {path} or {POPULATION_PATH} "
            "is missing from the parameter tree."
        )
    parent_path, _, name = path.rpartition(".")
    parent = _find(parameters, parent_path)
    sibling_name = name + PER_CAPITA_SUFFIX
    existing = parent.children.get(sibling_name)
    if existing is not None and existing.metadata.get(DERIVED_FROM) != path:
        raise ValueError(
            f"{per_capita_path(path)} already exists and was not derived from "
            f"{path}. Rename one of them; PolicyEngine derives "
            f"<national total>{PER_CAPITA_SUFFIX} series itself."
        )
    label = total.metadata.get("label", name)
    sibling = Parameter(
        per_capita_path(path),
        {
            "description": (
                f"{path} divided by {POPULATION_PATH}. PolicyEngine derives "
                "this series when it builds the tax-benefit system and uses "
                "it to uprate dollar inputs."
            ),
            "metadata": {
                "unit": total.metadata.get("unit", "currency-USD"),
                "label": f"{label} per capita",
                "economy": False,
                "household": False,
                DERIVED_FROM: path,
            },
            "values": _per_capita_values(total, population),
        },
    )
    if existing is not None:
        del parent.children[sibling_name]
    parent.add_child(sibling_name, sibling)
    # ``add_child`` leaves at-instant views built earlier without the child.
    parent.clear_parent_cache()


def _uprating_reference(parameter) -> str | None:
    meta = getattr(parameter, "metadata", {}).get("uprating")
    if isinstance(meta, dict):
        meta = meta.get("parameter")
    return meta if isinstance(meta, str) else None


def _per_capita_references(parameters) -> set[str]:
    """The per-capita series that parameters uprate by and the build adds:
    each reference, as written, to the ``_per_capita`` name of a national
    total that is not yet in the tree."""
    return {
        reference
        for parameter in parameters.get_descendants()
        if (reference := _uprating_reference(parameter))
        and reference.endswith(PER_CAPITA_SUFFIX)
        and is_national_total_path(reference[: -len(PER_CAPITA_SUFFIX)], parameters)
        and _find(parameters, reference) is None
    }


def _exists(parameters, path: str) -> bool:
    try:
        get_parameter(parameters, path)
    except ValueError:
        return False
    return True


def _uprating_reads(parameters, built: set[str]) -> dict[str, str]:
    """The path core's ``uprate_parameters`` reads for each parameter's
    ``uprating``, keyed by a label that names the parameter.

    Core uprates leaves only, so nodes are skipped: a scale's or a parent's
    ``uprating`` counts once it reaches the leaves, which happens before
    parameter uprating runs. ``self`` names the parameter itself. For any
    other reference, core tries, in order, the names
    ``get_scoped_uprating_dependency_names`` lists (for a grafted parameter,
    the reference moved to where it sits, then the reference as written) and
    reads the first that exists when parameter uprating runs: one in the
    tree, or one of the per-capita series the build adds first (``built``).
    Where none exists, core raises, and every name is returned, so that a
    per-capita name of a scoring-only series, which is never built, is
    reported as such.
    """
    paths = get_parameter_paths(parameters)
    reads = {}
    for node in parameters.get_descendants():
        reference = _uprating_reference(node)
        if not reference or not isinstance(node, Parameter):
            continue
        own_path = paths.get(id(node), node.name)
        if reference == "self":
            names = [own_path]
        else:
            names = get_scoped_uprating_dependency_names(node, reference, paths)
            found = [
                name for name in names if name in built or _exists(parameters, name)
            ]
            names = found[:1] or names
        for name in names:
            # Leaves have distinct paths, and at most one name per leaf equals
            # its reference, so each label is unique.
            label = f"Parameter {own_path}"
            if name != reference:
                label += f" (uprating: {reference})"
            reads[label] = name
    return reads


def add_per_capita_parameters_for_parameter_uprating(parameters) -> None:
    """Build the per-capita series that parameters uprate by.

    Call this before parameter uprating runs. Only totals that are complete
    at that point qualify: a total that is itself extended by parameter
    uprating would be divided before its projection exists. A parameter that
    uprates by a scoring-only series, or by its per-capita name, is rejected
    (``is_scoring_only_path``), for the path core reads for its ``uprating``
    (``_uprating_reads``).
    """
    references = _per_capita_references(parameters)
    check_no_scoring_only_uprating(parameters, _uprating_reads(parameters, references))
    for reference in sorted(references):
        total_path = reference[: -len(PER_CAPITA_SUFFIX)]
        if _uprating_reference(_find(parameters, total_path)) is not None:
            raise ValueError(
                f"{reference} is used to uprate a parameter, but {total_path} "
                "is itself extended by parameter uprating, so it is incomplete "
                "when parameter uprating runs."
            )
        _add_per_capita_parameter(parameters, total_path)


def add_per_capita_uprating(system) -> None:
    """Point every input variable that uprates by a national total at its
    per-capita sibling, building or refreshing the sibling parameters.

    Runs at the end of system init and again after every parameter reform, so
    a reform to a national total or to the population series reaches the
    series the variables uprate by.
    """
    from policyengine_us.data.economic_assumptions import (
        MICRODATA_UPRATING_OVERRIDES,
    )

    in_use = [variable.uprating for variable in system.variables.values()]
    in_use += list(MICRODATA_UPRATING_OVERRIDES.values())
    uses = {
        **{
            f"Variable {name}": variable.uprating
            for name, variable in system.variables.items()
            if variable.uprating
        },
        **{
            f"Dataset column {column}": path
            for column, path in MICRODATA_UPRATING_OVERRIDES.items()
        },
    }
    # A national total resolves to its ``_per_capita`` sibling, and a series
    # derived earlier is refreshed from the total its ``derived_from`` names,
    # which replaces that total's sibling wherever the series itself sits. A
    # sibling built earlier may carry the marker, which the refresh below
    # would drop, so check every sibling the refresh replaces too.
    for user, path in list(uses.items()):
        if is_national_total_path(path, system.parameters):
            uses[f"{user} (through {path})"] = per_capita_path(path)
        node = _find(system.parameters, path) if path else None
        derived_from = getattr(node, "metadata", {}).get(DERIVED_FROM)
        if derived_from and per_capita_path(derived_from) != path:
            uses[f"{user} (derived from {derived_from})"] = per_capita_path(
                derived_from
            )
    check_no_scoring_only_uprating(system.parameters, uses)
    unclassified = sorted({p for p in in_use if _is_unclassified_calibration_path(p)})
    if unclassified:
        raise ValueError(
            f"Uprating paths {unclassified} are under 'calibration' but are not "
            f"in a national-total family {NATIONAL_TOTAL_PREFIXES}. Dividing a "
            "state total or a head count by national population would be "
            "wrong, so add the family explicitly if it is a national total."
        )

    totals = {
        path for path in in_use if is_national_total_path(path, system.parameters)
    }
    # Series derived earlier, by a previous call or for parameter uprating:
    # refresh them from their totals.
    for path in in_use:
        parameter = _find(system.parameters, path) if path else None
        derived_from = getattr(parameter, "metadata", {}).get(DERIVED_FROM)
        if derived_from:
            totals.add(derived_from)
    for path in sorted(totals):
        _add_per_capita_parameter(system.parameters, path)
    for variable in system.variables.values():
        # A reform can replace an input with a computed variable, which inherits
        # the input's uprating. Assigning it would count as declaring uprating
        # on a computed variable, which core rejects. The inherited path is read
        # only in a period the variable has no formula for.
        if variable.is_input_variable() and is_national_total_path(
            variable.uprating, system.parameters
        ):
            variable.uprating = per_capita_path(variable.uprating)


def derived_per_capita_series(parameters) -> dict[str, Parameter]:
    """The per-capita series this module has added to the tree, by path."""
    series = {}
    for prefix in NATIONAL_TOTAL_PREFIXES:
        family = _find(parameters, prefix.rstrip("."))
        if family is None:
            continue
        for node in family.get_descendants():
            if getattr(node, "metadata", {}).get(DERIVED_FROM):
                series[node.name] = node
    return series


def detached_copy(series: Parameter) -> Parameter:
    """A copy of a series that belongs to no tree."""
    copied = series.clone()
    copied.parent = None
    return copied


def _derived_series_and_parent(parameters, path: str):
    parent_path, _, name = path.rpartition(".")
    parent = _find(parameters, parent_path)
    series = parent.children[name]
    if series.metadata.get(DERIVED_FROM) is None:
        raise ValueError(f"{path} was not derived by this module.")
    return parent, name, series


def remove_per_capita_series(parameters, path: str) -> None:
    """Remove a series this module added, so that the tree is as it was
    before ``add_per_capita_uprating`` added it."""
    parent, name, series = _derived_series_and_parent(parameters, path)
    del parent.children[name]
    if parent.__dict__.get(name) is series:
        delattr(parent, name)
    series.parent = None
    parent.clear_parent_cache()


def restore_per_capita_series(parameters, path: str, earlier: Parameter) -> None:
    """Put back, in place of the series at ``path``, an earlier version of it
    that ``add_per_capita_uprating`` replaced when it refreshed the series.

    ``earlier`` must belong to no tree (``detached_copy``).
    """
    parent, name, series = _derived_series_and_parent(parameters, path)
    # Assigning to the same key keeps the child's position.
    parent.children[name] = earlier
    if parent.__dict__.get(name) is series:
        setattr(parent, name, earlier)
    series.parent = None
    earlier.parent = parent
    parent.clear_parent_cache()


def per_capita_nodes_unchanged(parameters, series_paths, children_by_parent) -> bool:
    """Whether each of ``series_paths`` holds a series this module derived,
    and each parent in ``children_by_parent`` holds exactly the children
    named there: what removing and restoring series needs."""
    for path in series_paths:
        series = _find(parameters, path)
        if series is None or getattr(series, "metadata", {}).get(DERIVED_FROM) is None:
            return False
    for parent_path, names in children_by_parent.items():
        parent = _find(parameters, parent_path)
        if parent is None or set(getattr(parent, "children", {})) != names:
            return False
    return True


def restore_child_order(parameters, parent_path: str, order) -> None:
    """Put a node's children back in ``order``.

    Refreshing a series deletes it and adds it again, which moves it to the
    end of its parent's children, so restoring the earlier version in its
    key leaves it there.
    """
    parent = _find(parameters, parent_path)
    if set(parent.children) != set(order):
        raise ValueError(f"{parent_path} no longer holds the children recorded for it.")
    reordered = {name: parent.children[name] for name in order}
    parent.children.clear()
    parent.children.update(reordered)


def check_per_capita_series_is_current(parameters, total_path: str, period: str):
    """Raise if a derived series no longer equals its total over population.

    A parameter changed without going through ``modify_parameters`` leaves
    the derived series behind; uprating with it would silently ignore the
    change.
    """
    total = _find(parameters, total_path)
    population = _find(parameters, POPULATION_PATH)
    derived = _find(parameters, per_capita_path(total_path))
    if total is None or population is None or derived is None:
        return
    total_value, population_value = total(period), population(period)
    if total_value is None or not population_value:
        return
    expected = total_value / population_value
    if not math.isclose(derived(period), expected, rel_tol=1e-9):
        raise ValueError(
            f"{per_capita_path(total_path)} is out of date at {period}: "
            f"{derived(period)} against {expected}. A parameter changed "
            "outside modify_parameters; call add_per_capita_uprating(system)."
        )


__all__ = [
    "DERIVED_FROM",
    "NATIONAL_TOTAL_MARKER",
    "NATIONAL_TOTAL_PREFIXES",
    "POPULATION_PATH",
    "PER_CAPITA_SUFFIX",
    "ScoringOnlyUpratingError",
    "add_per_capita_parameters_for_parameter_uprating",
    "add_per_capita_uprating",
    "carries_marker_itself",
    "check_no_scoring_only_uprating",
    "check_per_capita_series_is_current",
    "derived_per_capita_series",
    "detached_copy",
    "is_national_total_path",
    "is_scoring_only_path",
    "per_capita_nodes_unchanged",
    "per_capita_path",
    "remove_per_capita_series",
    "restore_child_order",
    "restore_per_capita_series",
]
