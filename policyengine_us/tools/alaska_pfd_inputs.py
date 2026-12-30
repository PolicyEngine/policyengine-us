from numbers import Integral

from policyengine_core.periods import period

from policyengine_us.tools.general import has_input_for_period


STATE_INPUTS = ("state_code_str", "state_code", "state_name", "state_fips")
STATUS_INPUTS = ("immigration_status", "immigration_status_str")
DOMICILE_INPUTS = ("ak_nonimmigrant_status_allows_us_domicile",)

STATE_INPUT_SOURCE = "ak_pfd_state_input_source"
STATUS_INPUT_SOURCE = "ak_pfd_status_input_source"
DOMICILE_INPUT_SOURCE = "ak_pfd_domicile_input_source"


def _domicile_axis_sources(axes, default_period):
    # Core repeats the original people in each chart cell. Even the false
    # endpoint is an answer, but only for the person targeted by the axis.
    sources = {}
    for dimension in axes or ():
        if not isinstance(dimension, (list, tuple)):
            continue
        for axis in dimension:
            if not isinstance(axis, dict) or axis.get("name") not in DOMICILE_INPUTS:
                continue
            index = axis.get("index", 0)
            if not isinstance(index, Integral) or isinstance(index, bool):
                continue
            year = axis.get("period")
            if year is None:
                year = default_period
            if year is None:
                continue
            try:
                year = period(year)
            except (TypeError, ValueError):
                continue  # Core validates the original axis.
            if year.unit == "year" and year.size == 1:
                sources.setdefault(index, {})[str(year)] = 1
    return sources


def record_alaska_pfd_input_sources(situation, default_period):
    """Record which alias each row supplied before Core fills omitted rows."""
    result = situation.copy()
    domicile_axes = _domicile_axis_sources(situation.get("axes"), default_period)
    for plural, aliases, source_variable in (
        ("households", STATE_INPUTS, STATE_INPUT_SOURCE),
        ("people", STATUS_INPUTS, STATUS_INPUT_SOURCE),
        ("people", DOMICILE_INPUTS, DOMICILE_INPUT_SOURCE),
    ):
        entities = result.get(plural)
        if not isinstance(entities, dict):
            continue

        updated = entities.copy()
        for index, (name, entity) in enumerate(entities.items()):
            if not isinstance(entity, dict):
                continue
            sources = {}
            for source, alias in enumerate(aliases, start=1):
                values = entity.get(alias)
                if not isinstance(values, dict):
                    values = {default_period: values}
                for year, value in values.items():
                    if value is None or year is None:
                        continue
                    try:
                        year = period(year)
                    except (TypeError, ValueError):
                        continue  # Core validates the original input.
                    if year.unit == "year" and year.size == 1:
                        sources.setdefault(str(year), source)
            if source_variable == DOMICILE_INPUT_SOURCE and index in domicile_axes:
                sources.update(domicile_axes[index])
            if sources:
                updated[name] = {**entity, source_variable: sources}
        result[plural] = updated
    return result


def supplied_alaska_pfd_inputs(population, year, aliases, source_variable):
    """Yield each supplied alias and the rows for which it takes precedence."""
    simulation = population.simulation
    if has_input_for_period(simulation, source_variable, year):
        sources = population(source_variable, year)
        for source, alias in enumerate(aliases, start=1):
            rows = sources == source
            if rows.any():
                yield alias, rows
        return

    # A flat situation or a directly supplied array gives every row a value.
    for alias in aliases:
        if has_input_for_period(simulation, alias, year):
            yield alias, True
            return
