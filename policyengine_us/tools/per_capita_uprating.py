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
  sibling or divides a marked total by population. Rebuilding existing
  series checks them even when no variable reads them;
- deriving a reform system from a default system whose built per-capita
  sibling has since been marked itself raises (``derive_reform_system``),
  since derivation removes or restores that sibling before the check; a
  marker on its total, or on a node above, stays in the copy, and the
  rebuild checks it against what the reformed system uprates by;
- a reform applied after the build that the check rejects raises
  ``ScoringOnlyUpratingError``; as with any reform that raises, core keeps
  what its modifier wrote, so build a new simulation;
- and dataset extension rejects a column that uprates by it, or by a
  national total whose per-capita sibling is marked.
"""

import copyreg
import math

from policyengine_core.parameters import Parameter
from policyengine_core.parameters.operations.get_parameter import get_parameter
from policyengine_core.parameters.operations.uprate_parameters import (
    get_parameter_paths,
    get_scoped_uprating_dependency_names,
)
from policyengine_core.taxbenefitsystems.index_parameters import INDEX_PARAMETER_KEY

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


def _check_derived_series_rebuilds(parameters, series) -> None:
    """Check even unreferenced derived series before a refresh changes them.

    Each refresh rebuilds the sibling of the total named in ``derived_from``,
    regardless of where a copy of an earlier series now sits. Check both
    that sibling and the original path so neither marker is lost on refresh.
    """
    uses = {}
    for path, node in series.items():
        uses[f"Derived series {path}"] = path
        total = node.metadata[DERIVED_FROM]
        sibling = per_capita_path(total)
        if sibling != path:
            uses[f"Derived series {path} (derived from {total})"] = sibling
    check_no_scoring_only_uprating(parameters, uses)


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


def _per_capita_value(total_value, population_value) -> float | None:
    """Total over population, or None where either is undefined.

    A None total (a reform can end a series with ``None``), a None population
    or a zero population leaves the per-capita series undefined at that
    instant. Holding the previous value instead would let an input keep
    growing on a series that no longer exists.
    """
    if total_value is None or not population_value:
        return None
    return total_value / population_value


def _per_capita_values(
    total: Parameter, population: Parameter
) -> dict[str, float | None]:
    """Total divided by population at every instant either series changes.

    Instants are limited to the span the total covers. After its last value
    the total is flat only because the projection ends, so the per-capita
    series is held flat there too and amounts per record stop changing.
    Where the total or population is undefined, so is the series
    (``_per_capita_value``).
    """
    total_instants = [entry.instant_str for entry in total.values_list]
    first, last = min(total_instants), max(total_instants)
    instants = set(total_instants) | {
        entry.instant_str
        for entry in population.values_list
        if first <= entry.instant_str <= last
    }
    return {
        instant_str: _per_capita_value(total(instant_str), population(instant_str))
        for instant_str in sorted(instants)
    }


def _series_values(series: Parameter) -> dict[str, float | None]:
    return {entry.instant_str: entry.value for entry in series.values_list}


def _series_metadata(total_path: str, total: Parameter) -> dict[str, str]:
    """The unit and label a series derived from ``total`` carries."""
    name = total_path.rpartition(".")[2]
    return {
        "unit": total.metadata.get("unit", "currency-USD"),
        "label": f"{total.metadata.get('label', name)} per capita",
    }


def _series_is_current(
    series: Parameter, total_path: str, total: Parameter, population: Parameter
) -> bool:
    """Whether ``series`` holds what ``total`` over ``population`` gives: its
    values, unit and label."""
    return _series_values(series) == _per_capita_values(total, population) and all(
        series.metadata.get(key) == value
        for key, value in _series_metadata(total_path, total).items()
    )


def _add_per_capita_parameter(
    parameters, path: str, keep_unchanged: bool = False
) -> bool:
    """Build or refresh ``<path>_per_capita``; return whether the tree changed.

    With ``keep_unchanged``, a series that already holds the values its total
    and population give is left in place, so a reform that changes neither
    keeps every node, and the at-instant caches above it, as they were.
    """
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
    if (
        keep_unchanged
        and existing is not None
        and _series_is_current(existing, path, total, population)
    ):
        return False
    metadata = _series_metadata(path, total)
    sibling = Parameter(
        per_capita_path(path),
        {
            "description": (
                f"{path} divided by {POPULATION_PATH}. PolicyEngine derives "
                "this series when it builds the tax-benefit system and uses "
                "it to uprate dollar inputs."
            ),
            "metadata": {
                "unit": metadata["unit"],
                "label": metadata["label"],
                # Growth series: each run's current-law system takes this
                # series from the run, and a change to it has an effect in a
                # society-wide run.
                INDEX_PARAMETER_KEY: True,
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
    return True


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
    """The path core's growth step reads for each parameter's ``uprating``,
    keyed by a label that names the parameter.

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


def add_per_capita_uprating(
    system, keep_unchanged: bool = True, add_missing: bool = True, replaced=None
) -> bool:
    """Point every input variable that uprates by a national total at its
    per-capita sibling, building or refreshing the sibling parameters.

    Runs at the end of system init and again after every reform a
    ``CountryTaxBenefitSystem`` or a simulation applies, so a reform to a
    national total or to the population series reaches the series the
    variables uprate by. Returns whether any series was added or replaced.

    A series whose total and population are unchanged is left in place unless
    ``keep_unchanged`` is false. Construction passes false: it replaces every
    series it finds, and ``derive_reform_system`` undoes exactly those
    replacements.

    With ``add_missing`` false, only series already in the tree are refreshed,
    and an input on a total with no series keeps the total. A built system
    passes false: a simulation's branches share its variables but may read
    other trees, so a series added to one tree would leave an input the
    others read pointing at a series they lack.

    Either way, a series a variable already reads is rebuilt where the tree
    lacks it (``series_read_but_missing``): a reform that replaces the tree,
    such as core's ``Reform.modify_parameters``, which installs a copy of its
    baseline's tree, would otherwise leave that variable unable to uprate.

    ``replaced`` is the tree a reform put this one in place of, if any. Each
    series it held is rebuilt where this tree lacks it (``series_dropped``),
    whether or not a variable reads it now: a simulation's branches share its
    variables but can hold other trees, so an input that a later reform points
    at the series on one tree reads it on every tree.
    """
    from policyengine_us.data.economic_assumptions import (
        MICRODATA_UPRATING_OVERRIDES,
    )

    parameters = system.parameters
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
    in_use = list(uses.values())
    # A national total resolves to its ``_per_capita`` sibling, and a series
    # derived earlier is refreshed from the total its ``derived_from`` names,
    # which replaces that total's sibling wherever the series itself sits. A
    # sibling built earlier may carry the marker, which the refresh below
    # would drop, so check every sibling the refresh replaces too.
    referenced_totals = set()
    for user, path in list(uses.items()):
        if is_national_total_path(path, parameters):
            uses[f"{user} (through {path})"] = per_capita_path(path)
        node = _find(parameters, path) if path else None
        derived_from = getattr(node, "metadata", {}).get(DERIVED_FROM)
        if derived_from:
            referenced_totals.add(derived_from)
            if per_capita_path(derived_from) != path:
                uses[f"{user} (derived from {derived_from})"] = per_capita_path(
                    derived_from
                )
    check_no_scoring_only_uprating(parameters, uses)
    existing_series = derived_per_capita_series(parameters)
    _check_derived_series_rebuilds(parameters, existing_series)
    unclassified = sorted({p for p in in_use if _is_unclassified_calibration_path(p)})
    if unclassified:
        raise ValueError(
            f"Uprating paths {unclassified} are under 'calibration' but are not "
            f"in a national-total family {NATIONAL_TOTAL_PREFIXES}. Dividing a "
            "state total or a head count by national population would be "
            "wrong, so add the family explicitly if it is a national total."
        )

    totals = {path for path in in_use if is_national_total_path(path, parameters)}
    # Readers may name a copy of a derived series grafted outside the national
    # total families. Keep the refresh of the total named by such readers.
    totals.update(referenced_totals)
    # Series derived earlier, by a previous call or for parameter uprating:
    # refresh them from their totals, whether or not a variable still uprates
    # by them, since a formula can read one directly.
    totals.update(series.metadata[DERIVED_FROM] for series in existing_series.values())
    if not add_missing:
        totals = {path for path in totals if derived_series_path(parameters, path)}
    # A series a variable already reads is not a new one: put it back where a
    # reform left the tree without it. Every system sharing the variable
    # needs it already, so no reader gains a dependency.
    totals |= series_read_but_missing(in_use, parameters)
    if replaced is not None:
        totals |= series_dropped(replaced, parameters)
    changed = False
    for path in sorted(totals):
        changed |= _add_per_capita_parameter(
            parameters, path, keep_unchanged=keep_unchanged
        )
    for name, series in per_capita_targets(system.variables, parameters).items():
        system.variables[name].uprating = series
    return changed


def total_uprated_inputs(variables, parameters=None) -> dict[str, str]:
    """The input variables that uprate by a national total, with that total.

    A reform can replace an input with a computed variable, which inherits the
    input's uprating. Assigning it would count as declaring uprating on a
    computed variable, which core rejects, so only inputs are listed. The
    inherited path is read only in a period the variable has no formula for.
    A series marked for scoring is not a national total, so a caller checking
    a supplied core system can leave its rejection to the calculation check.
    """
    return {
        name: variable.uprating
        for name, variable in variables.items()
        if is_national_total_path(variable.uprating, parameters)
        and variable.is_input_variable()
    }


def per_capita_targets(variables, parameters) -> dict[str, str]:
    """The inputs that uprate by a national total whose derived per-capita
    series is in ``parameters``, with the path of that series.

    A node at ``<total>_per_capita`` that this module did not derive from the
    total is not a target: building over it is refused
    (``_add_per_capita_parameter``).
    """
    targets = {}
    for name, total in total_uprated_inputs(variables, parameters).items():
        series = derived_series_path(parameters, total)
        if series is not None:
            targets[name] = series
    return targets


def derived_series_path(parameters, total: str) -> str | None:
    """The path of the per-capita series this module derived from ``total``,
    if ``parameters`` holds one and neither it nor its total is marked for
    scoring, or None."""
    path = per_capita_path(total)
    if is_scoring_only_path(parameters, path):
        return None
    series = _find(parameters, path)
    if series is not None and series.metadata.get(DERIVED_FROM) == total:
        return path
    return None


def series_read_but_missing(paths, parameters) -> set[str]:
    """The national totals whose derived series one of ``paths`` names but
    ``parameters`` lacks, where the tree holds the total and the population.

    A variable pointed at ``<total>_per_capita`` reads that node in every
    tree a system sharing the variable holds. A reform can replace a tree
    with one that lacks it: core's ``Reform.modify_parameters`` installs a
    deep copy of the reform's baseline tree, which, for a supplied core
    ``Reform`` instance, lacks the series construction built on a private
    copy (``refresh_stale_per_capita_series``).
    """
    totals = set()
    if _find(parameters, POPULATION_PATH) is None:
        return totals
    for path in paths:
        if not path or not path.endswith(PER_CAPITA_SUFFIX):
            continue
        total = path[: -len(PER_CAPITA_SUFFIX)]
        if (
            is_national_total_path(total, parameters)
            and _find(parameters, path) is None
            and _find(parameters, total) is not None
        ):
            totals.add(total)
    return totals


def series_dropped(replaced, parameters) -> set[str]:
    """The national totals whose derived series ``replaced`` held but
    ``parameters``, a tree a reform put in its place, lacks, where
    ``parameters`` holds the total and the population.

    A node at the series path that this module did not derive is not
    counted: the path is not missing.
    """
    return series_read_but_missing(
        (
            per_capita_path(series.metadata[DERIVED_FROM])
            for series in derived_per_capita_series(replaced).values()
        ),
        parameters,
    )


class DerivedSeriesWriteError(ValueError):
    """A reform wrote to a series this module derives from a national total.

    The series are rebuilt from their totals after every reform, so a value a
    reform set on one would be replaced without notice.
    """

    def __init__(self, written: dict[str, str]):
        self.written = dict(written)
        super().__init__(
            f"A reform set {sorted(written)}, which PolicyEngine derives from "
            f"{sorted(set(written.values()))} over population and rebuilds after "
            "every reform. Reform the national total instead."
        )

    def __reduce__(self):
        # Rebuild without ``__init__``, from the ``args`` and attributes the
        # error holds now: ``args`` holds the message and ``__dict__`` the
        # series in ``written``, so pickle and ``copy`` keep both as they are,
        # even after either was changed.
        return copyreg.__newobj__, (type(self), *self.args), self.__dict__


def marked_per_capita_series(parameters) -> dict[str, str]:
    """The derived series ``Parameter.update`` marked modified, each with its
    total. The series this module builds are never marked."""
    return {
        path: series.metadata[DERIVED_FROM]
        for path, series in sorted(derived_per_capita_series(parameters).items())
        if getattr(series, "modified", False)
    }


def newly_marked_per_capita_series(parameters, earlier) -> dict[str, str]:
    """The derived series ``Parameter.update`` marked modified that were not
    marked in ``earlier`` (a mapping from path to series), each with its
    total."""
    return {
        path: total
        for path, total in marked_per_capita_series(parameters).items()
        if not getattr(earlier.get(path), "modified", False)
    }


def refuse_direct_writes(parameters) -> None:
    """Raise if ``Parameter.update`` marked a derived series modified.

    Used for a supplied system: core builds a ``Reform`` instance before
    policyengine-us sees it. A mark is found whatever the value; the
    instance's other writes are found by comparing its series with those of
    the system it was built from (``refuse_supplied_instance_writes``).
    """
    written = marked_per_capita_series(parameters)
    if written:
        raise DerivedSeriesWriteError(written)


def _reform_dictionaries(reform):
    """The parameter dictionaries ``reform`` applies: itself if it is one, the
    one a ``Reform.from_dict`` class holds, and each tuple member's."""
    if isinstance(reform, tuple):
        for member in reform:
            yield from _reform_dictionaries(member)
    elif isinstance(reform, dict):
        yield reform
    elif isinstance(getattr(reform, "parameter_values", None), dict):
        yield reform.parameter_values


def refuse_series_keys(parameters, reform) -> None:
    """Raise, before any of ``reform`` applies, if a reform dictionary in it
    names a series derived in ``parameters``."""
    written = {}
    for values in _reform_dictionaries(reform):
        for key in values:
            node = _find(parameters, str(key))
            total = getattr(node, "metadata", {}).get(DERIVED_FROM)
            if total:
                written[str(key)] = total
    if written:
        raise DerivedSeriesWriteError(written)


def per_capita_series_state(parameters) -> dict[str, Parameter]:
    """A copy of each derived series in ``parameters``, by path, that later
    writes to the tree do not reach."""
    return {
        path: detached_copy(series)
        for path, series in derived_per_capita_series(parameters).items()
    }


def _same_series(series: Parameter, other: Parameter) -> bool:
    return _series_values(series) == _series_values(other) and all(
        series.metadata.get(key) == other.metadata.get(key) for key in ("unit", "label")
    )


def displaced_per_capita_series(parameters, before) -> dict[str, str]:
    """The paths where ``before`` held a derived series and ``parameters`` now
    holds a node that is not a series derived from the same total, each with
    that total.

    The checks, the rebuild and the extension's freshness check all find a
    series by its ``derived_from`` mark. A reform that removes the mark, or
    puts an unmarked parameter at the path, would leave a value none of them
    sees as a series. A path the reform left empty is not counted: the
    rebuild puts back a series an input reads (``series_read_but_missing``).
    """
    displaced = {}
    for path, earlier in before.items():
        total = earlier.metadata.get(DERIVED_FROM)
        node = _find(parameters, path)
        if node is None:
            continue
        if getattr(node, "metadata", {}).get(DERIVED_FROM) != total:
            displaced[path] = total
    return displaced


def written_per_capita_series(parameters, before, *also_earlier) -> dict[str, str]:
    """The derived series in ``parameters`` a reform wrote, each with its total.

    ``before`` maps each path to the series as it stood before the reform
    (``per_capita_series_state``, or the series of a tree the reform could
    reach only through a copy). ``also_earlier`` are other states a series
    may have been copied from. A series was written if ``before`` held it, it
    matches none of those states, and it no longer holds its total over
    population. A reform to a total or to population leaves the series as
    they were until they are rebuilt, and a series that holds its total over
    population loses nothing when it is rebuilt. A path ``before`` held that
    now holds a node without the series' mark was written too
    (``displaced_per_capita_series``), whatever its values.
    """
    population = _find(parameters, POPULATION_PATH)
    written = displaced_per_capita_series(parameters, before)
    for path, series in derived_per_capita_series(parameters).items():
        if path not in before or path in written:
            continue
        if any(
            path in state and _same_series(series, state[path])
            for state in (before, *also_earlier)
        ):
            continue
        total_path = series.metadata[DERIVED_FROM]
        total = _find(parameters, total_path)
        if (
            total is not None
            and population is not None
            and _series_is_current(series, total_path, total, population)
        ):
            continue
        written[path] = total_path
    return written


def refresh_existing_per_capita_series(parameters) -> bool:
    """Rebuild each derived series already in ``parameters`` from its total
    over population, leaving a current one in place. Adds no series and
    touches no variable. Returns whether any series was replaced.

    Construction calls this after each reform it applies, as core's
    application of the reform after construction does through
    ``refresh_per_capita_series_after_reform``, so a reform, or a later member
    of a tuple, that reads a series after another reforms its total reads the
    same values on every application.
    """
    changed = False
    existing_series = derived_per_capita_series(parameters)
    _check_derived_series_rebuilds(parameters, existing_series)
    for series in existing_series.values():
        changed |= _add_per_capita_parameter(
            parameters, series.metadata[DERIVED_FROM], keep_unchanged=True
        )
    return changed


def stale_per_capita_series(parameters) -> list[str]:
    """The derived series that no longer equal their total over population,
    in values, unit or label (``_series_is_current``).

    Core builds a ``Reform`` instance (``Reform.from_dict(...)(system)``, or
    the YAML test runner's inline reforms) by writing to a cloned tree without
    running any policyengine-us code, so the series in that tree keep the
    values derived before the reform.
    """
    population = _find(parameters, POPULATION_PATH)
    stale = []
    for path, series in sorted(derived_per_capita_series(parameters).items()):
        total_path = series.metadata[DERIVED_FROM]
        total = _find(parameters, total_path)
        if (
            is_scoring_only_path(parameters, path)
            or is_scoring_only_path(parameters, per_capita_path(total_path))
            or total is None
            or population is None
            or not _series_is_current(series, total_path, total, population)
        ):
            stale.append(path)
    return stale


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
    # After the total's last value the series holds the value it had there
    # (``_per_capita_values``), so a total that a reform ends early, such as
    # ``{total: {"2026-01-01": v}}``, is compared at that last instant.
    last = max(entry.instant_str for entry in total.values_list)
    at = min(str(period), last)
    expected = _per_capita_value(total(at), population(at))
    actual = derived(period)
    if expected is None and actual is None:
        return
    if (
        expected is None
        or actual is None
        or not math.isclose(actual, expected, rel_tol=1e-9)
    ):
        raise ValueError(
            f"{per_capita_path(total_path)} is out of date at {period}: "
            f"{actual} against {expected}. A parameter changed without "
            "policyengine-us rebuilding the series; call "
            "add_per_capita_uprating(system)."
        )


__all__ = [
    "DERIVED_FROM",
    "DerivedSeriesWriteError",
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
    "derived_series_path",
    "detached_copy",
    "displaced_per_capita_series",
    "is_national_total_path",
    "is_scoring_only_path",
    "marked_per_capita_series",
    "per_capita_nodes_unchanged",
    "refuse_direct_writes",
    "per_capita_path",
    "newly_marked_per_capita_series",
    "per_capita_series_state",
    "refresh_existing_per_capita_series",
    "refuse_series_keys",
    "remove_per_capita_series",
    "restore_child_order",
    "per_capita_targets",
    "restore_per_capita_series",
    "series_dropped",
    "series_read_but_missing",
    "stale_per_capita_series",
    "total_uprated_inputs",
    "written_per_capita_series",
]
