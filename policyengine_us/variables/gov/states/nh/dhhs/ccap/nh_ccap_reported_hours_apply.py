from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_filers_are_parents import (
    calculated_filers_are_parents,
)


def _monthly_flag(spm_unit, period, parameters, name, formula):
    """Use the formula for units omitted from a partial monthly input."""
    value = spm_unit(name, period)
    simulation = spm_unit.simulation
    if not has_input_for_period(simulation, name, period):
        return value
    situation = (
        simulation.situation_input
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    default = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
        simulation, "default_input_period", None
    )

    def entered(entry):
        dated = entry if isinstance(entry, dict) else {default: entry}
        return any(
            flag is not None and (key is None or to_period(key).contains(period))
            for key, flag in dated.items()
        )

    units = situation.get("spm_units", {})
    entries = [entered(unit.get(name)) for unit in units.values()]
    # A direct array applies to every unit. Axes repeat units in order.
    if not any(entries) or all(entries) or spm_unit.count % len(entries):
        return value
    supplied = np.tile(entries, spm_unit.count // len(entries))
    return where(supplied, value, formula(spm_unit, period, parameters))


def reported_hours_apply(spm_unit, period, parameters):
    return _monthly_flag(
        spm_unit,
        period,
        parameters,
        "nh_ccap_reported_hours_apply",
        calculated_reported_hours_apply,
    )


def _self_employment(person, period, parameters):
    """Who is self-employed, and yearly net self-employment income in cents."""
    p = parameters(period).gov.states.nh.dhhs.ccap.income.countable_income
    year = period.this_year
    cents = [
        np.rint(person(source, year).astype(np.float64) * 100)
        for source in p.self_employment_sources
    ]
    has_income = np.any([amount != 0 for amount in cents], axis=0)
    return person("is_self_employed", year) | has_income, sum(cents)


class nh_ccap_reported_hours_apply(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.NH
    label = "New Hampshire CCAP can rely on the parents' reported weekly hours"
    documentation = (
        "In the first two years of self-employment, a parent's hours are the "
        "reported ones. After that, they are net monthly income divided by "
        "4.33 weeks and the federal minimum wage. How long a parent has been "
        "self-employed is not an input, so this is false when a self-employed "
        "parent's net income falls short of full-time hours. It is also false "
        "when nh_ccap_filers_are_parents is false, because a filer's hours may "
        "then not be a parent's hours."
    )
    reference = "https://www.gc.nh.gov/rules/state_agencies/he-c6900.html"

    def formula(spm_unit, period, parameters):
        return calculated_reported_hours_apply(spm_unit, period, parameters)


def calculated_reported_hours_apply(spm_unit, period, parameters):
    from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_service_level import (
        NHCCAPServiceLevel,
    )

    p = parameters(period).gov.states.nh.dhhs.ccap
    person = spm_unit.members
    year = period.this_year
    is_self_employed, cents = _self_employment(person, period, parameters)
    # He-C 6910.07(o)(2): weekly net income over the federal minimum wage,
    # rounded up. One cent a year is 0.00003 hours, so six decimals keep it.
    monthly_income = cents / 100 / MONTHS_IN_YEAR
    weekly_income = monthly_income / p.cost_share.weeks_per_month
    hours = weekly_income / parameters(period).gov.dol.minimum_wage
    level = p.service_level.authorized_hours.calc(max_(np.ceil(np.round(hours, 6)), 0))
    falls_short = is_self_employed & (level != NHCCAPServiceLevel.FULL_TIME.index)
    is_head_or_spouse = person("is_tax_unit_head_or_spouse", year)
    has_shortfall = spm_unit.any(is_head_or_spouse & falls_short)
    filers_are_parents = _monthly_flag(
        spm_unit,
        period,
        parameters,
        "nh_ccap_filers_are_parents",
        calculated_filers_are_parents,
    )
    return filers_are_parents & ~has_shortfall
