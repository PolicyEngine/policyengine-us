"""Which series an amount may grow with: national totals, the series of a
total per person, and series that are not totals.

Household weights grow with total population
(``calibration.gov.census.populations.total``). A dollar input that also
grows with a national total, such as a CBO income projection or an IRS
Statistics of Income series, would count population growth twice: once in
the amount and once in the weight. So it grows with the total divided by
population: the series ``<total>_per_capita`` beside the total, a calculated
parameter (``parameter_calculations/per_capita.py``) that core calculates in
the build and again after every reform to the total or the population.
Variables and parameters name that series. A variable that names the total
itself, such as one a reform adds, is pointed at the series as it is
registered (``CountryTaxBenefitSystem.load_variable``), and a dataset column
that names a total ages with its series (``data/economic_assumptions.py``).

Series that are already per-person rates or price indices (CMS per-capita
spending, CMS premiums per enrollee, CPI-U) are not national totals, nor is
the population series that the weights grow with.

A series in a national-total family that is not a total, such as a head count
or an average benefit kept for scoring, sets ``national_total: false`` in its
metadata. Nothing may grow with it, or with the ``_per_capita`` name it would
have:

- building the system rejects a parameter whose ``uprating`` names it, read as
  core reads the reference, so a relative reference or ``self`` counts too,
  and a variable or dataset column that grows with it, directly or through a
  national total whose per-capita series carries the marker
  (``check_uprating_references``);
- registering a variable that grows with it raises, during the build or after
  it, as when a reform is applied to a running simulation
  (``CountryTaxBenefitSystem.load_variable``);
- calculating a variable that grows with it raises, however it was registered
  or its ``uprating`` set, including on a core ``Reform`` instance, which
  registers variables through core's own loader, and on core's own
  simulation classes, such as the ones core's ``SimulationBuilder`` and the
  YAML test runner build (``ScoringOnlyUpratingCheck`` and
  ``_install_scoring_only_uprating_check`` in ``system.py``). The check runs
  as ``_calculate`` starts, so a holder or macro-cache read inside it is
  checked; a result core's fast cache already holds is returned by
  ``calculate`` before ``_calculate`` runs, unchecked;
- storing long-term care insurance income raises before anything is written
  when the variable grows with it, since storing it ages later months
  outside a calculation (``_check_ltci_uprating_before_writing``);
- and dataset extension rejects a column that grows with it, or with a
  national total whose per-capita series is marked.
"""

from policyengine_core.parameters import Parameter, read_uprating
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
# The function that calculates a total per person.
PER_CAPITA_FUNCTION = (
    "policyengine_us.parameter_calculations.per_capita:total_per_person"
)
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
    the ``_per_capita`` series of one.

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
    total, not the series of a total per person, not already a per-person
    rate, not the population series."""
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


def per_capita_series_path(parameters, total: str) -> str | None:
    """The path of the series of ``total`` per person, if ``parameters``
    holds one that ``total_per_person`` calculates from ``total`` and neither
    it nor its total is marked for scoring, or None."""
    path = per_capita_path(total)
    if is_scoring_only_path(parameters, path):
        return None
    series = _find(parameters, path)
    calculated = getattr(series, "metadata", {}).get("calculated")
    if (
        isinstance(calculated, dict)
        and calculated.get("function") == PER_CAPITA_FUNCTION
        and total in (calculated.get("inputs") or ())
    ):
        return path
    return None


def _uprating_reference(parameter) -> str | None:
    """The path of the index ``parameter``'s ``uprating`` names, as written:
    ``self`` for a parameter that grows at its own rate, or None."""
    metadata = getattr(parameter, "metadata", {}).get("uprating")
    if metadata is None:
        return None
    if metadata == "self":
        return "self"
    rule = read_uprating(metadata, parameter=parameter).rule
    index = getattr(rule, "index", None)
    return index.parameter if index is not None else "self"


def _exists(parameters, path: str) -> bool:
    try:
        get_parameter(parameters, path)
    except ValueError:
        return False
    return True


def _uprating_reads(parameters) -> dict[str, str]:
    """The path core's growth step reads for each parameter's ``uprating``,
    keyed by a label that names the parameter.

    Core grows leaves only, so nodes are skipped: a scale's or a parent's
    ``uprating`` counts once it reaches the leaves, which happens before
    growth runs. ``self`` names the parameter itself. For any other
    reference, core tries, in order, the names
    ``get_scoped_uprating_dependency_names`` lists (for a grafted parameter,
    the reference moved to where it sits, then the reference as written) and
    reads the first that exists. Where none exists, every name is returned.
    """
    paths = get_parameter_paths(parameters)
    reads = {}
    for node in parameters.get_descendants():
        if not isinstance(node, Parameter):
            continue
        reference = _uprating_reference(node)
        if not reference:
            continue
        own_path = paths.get(id(node), node.name)
        if reference == "self":
            names = [own_path]
        else:
            names = get_scoped_uprating_dependency_names(node, reference, paths)
            found = [name for name in names if _exists(parameters, name)]
            names = found[:1] or names
        for name in names:
            # Leaves have distinct paths, and at most one name per leaf equals
            # its reference, so each label is unique.
            label = f"Parameter {own_path}"
            if name != reference:
                label += f" (uprating: {reference})"
            reads[label] = name
    return reads


def check_parameter_uprating(parameters) -> None:
    """Raise if a parameter in ``parameters`` grows with a series marked
    ``national_total: false``, or with that series' per-capita name.

    It reads the series core's growth step reads (``_uprating_reads``).
    """
    check_no_scoring_only_uprating(parameters, _uprating_reads(parameters))


def check_uprating_references(system) -> None:
    """Raise if a parameter, a variable or a dataset column grows with a
    series it may not grow with.

    That is a series marked ``national_total: false``, or its per-capita
    name; for a variable or dataset column also a national total whose
    per-capita series is so marked, and a ``calibration`` path that is
    neither a national total, nor a per-person rate, nor the population;
    and for an input variable a national total itself, which it should name
    the series per person of. The build runs this once the reform it was
    given has applied: on the whole tree it takes seconds, so a reform
    applied to a built system isn't checked here. Variables are checked as
    they register and as they are calculated.
    """
    from policyengine_us.data.economic_assumptions import (
        MICRODATA_UPRATING_OVERRIDES,
    )

    parameters = system.parameters
    check_parameter_uprating(parameters)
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
    in_use = set(uses.values())
    for user, path in list(uses.items()):
        if is_national_total_path(path, parameters):
            uses[f"{user} (through {path})"] = per_capita_path(path)
    check_no_scoring_only_uprating(parameters, uses)
    for name, variable in system.variables.items():
        if names_a_national_total(variable, parameters):
            raise ValueError(
                _national_total_input_message(
                    f"Variable {name}", variable.uprating, parameters
                )
            )
    unclassified = sorted(
        path for path in in_use if _is_unclassified_calibration_path(path)
    )
    if unclassified:
        raise ValueError(
            f"Uprating paths {unclassified} are under 'calibration' but are not "
            f"in a national-total family {NATIONAL_TOTAL_PREFIXES}. Dividing a "
            "state total or a head count by national population would be "
            "wrong, so add the family explicitly if it is a national total."
        )


def names_a_national_total(variable, parameters) -> bool:
    """Whether ``variable`` is an input that grows with a national total.

    A variable with a formula can name one: core grows only inputs.
    """
    is_input = getattr(variable, "is_input_variable", None)
    return (
        is_national_total_path(variable.uprating, parameters)
        and is_input is not None
        and is_input()
    )


def _missing_series_message(user: str, total: str) -> str:
    return (
        f"{user} grows with the national total {total}, which has no series "
        f"per person at {per_capita_path(total)}. Growing with the total would "
        "count population growth twice, since household weights grow with "
        "population. Add the series beside the total, calculated by "
        "total_per_person (policyengine_us/parameter_calculations/"
        "per_capita.py), and name it."
    )


def _national_total_input_message(user: str, total: str, parameters) -> str:
    """Why ``user``, an input the build didn't point at a series, can't grow
    with the national total ``total``, and what to name instead.

    The model's own variables load before the parameters, so nothing points
    them at a series.
    """
    series = per_capita_series_path(parameters, total)
    if series is None:
        return _missing_series_message(user, total)
    return (
        f"{user} grows with the national total {total}. Name its series per "
        f"person, {series}, instead: growing with the total would count "
        "population growth twice, since household weights grow with population."
    )


def point_input_at_per_capita_series(variable, parameters) -> None:
    """Point ``variable``, an input that grows with a national total, at the
    series of that total per person.

    Raises ``ScoringOnlyUpratingError`` if that series, or its total, is
    marked ``national_total: false``, and ``ValueError`` if ``parameters``
    holds no such series. A variable with a formula keeps what it names.
    """
    if not names_a_national_total(variable, parameters):
        return
    total = variable.uprating
    check_no_scoring_only_uprating(
        parameters,
        {f"Variable {variable.name} (through {total})": per_capita_path(total)},
    )
    series = per_capita_series_path(parameters, total)
    if series is None:
        raise ValueError(_missing_series_message(f"Variable {variable.name}", total))
    variable.uprating = series


__all__ = [
    "NATIONAL_TOTAL_MARKER",
    "NATIONAL_TOTAL_PREFIXES",
    "PER_CAPITA_FUNCTION",
    "PER_CAPITA_SUFFIX",
    "POPULATION_PATH",
    "ScoringOnlyUpratingError",
    "check_no_scoring_only_uprating",
    "check_parameter_uprating",
    "check_uprating_references",
    "is_national_total_path",
    "is_scoring_only_path",
    "names_a_national_total",
    "per_capita_path",
    "per_capita_series_path",
    "point_input_at_per_capita_series",
]
