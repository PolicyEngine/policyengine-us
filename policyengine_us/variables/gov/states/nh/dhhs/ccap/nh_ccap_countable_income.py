from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.eligibility.nh_ccap_student_earnings_unsettled import (
    student_earnings_status,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_assistance_group_member import (
    assistance_group_member,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


def all_source_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.nh.dhhs.ccap.income.countable_income
    return add(spm_unit, period, p.earned_sources + p.sources)


def annual_countable_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.nh.dhhs.ccap.income.countable_income
    person = spm_unit.members
    year = period.this_year
    # He-C 6910.06(c)(1): a grandparent's income doesn't count when parent ids
    # show three generations in the home.
    parent = linked_child_count(person, year) > 0
    grandparent = linked_child_count(person, year, parent) > 0
    counted = assistance_group_member(person, year) & ~grandparent
    dependent_student, _ = student_earnings_status(person, year, p)
    # Pool annual sources before prorating. Dividing each member's
    # float32 wages first can push an exact limit into the next step.
    annual = np.zeros(person.count, dtype=np.float64)
    ambiguous = np.zeros(person.count, dtype=bool)
    for source in p.earned_sources + p.sources:
        amount = where(counted, person(source, year), 0)
        if source in p.earned_sources:
            amount = where(dependent_student, 0, amount)
        # Adjacent cents can have identical float32 representations.
        ambiguous |= np.abs(np.spacing(amount)) > 0.01
        annual += np.round(amount.astype(np.float64), 2)
    return np.round(spm_unit.sum(annual), 2), ~spm_unit.any(ambiguous)


def calculated_income(spm_unit, period, parameters):
    annual, _ = annual_countable_income(spm_unit, period, parameters)
    monthly = annual / MONTHS_IN_YEAR
    unsettled = spm_unit("nh_ccap_student_earnings_unsettled", period.this_year)
    if unsettled.any():
        return where(
            unsettled, all_source_income(spm_unit, period, parameters), monthly
        )
    return monthly


def monthly_income_and_override(spm_unit, period, parameters):
    name = "nh_ccap_countable_income"
    monthly = spm_unit(name, period)
    simulation = spm_unit.simulation
    supplied = np.full(spm_unit.count, has_input_for_period(simulation, name, period))
    if not supplied.any():
        return monthly, supplied

    # Core fills omitted units with zero when a different unit enters income.
    # A directly supplied array covers every unit. Axes repeat units in order.
    situation = (
        simulation.situation_input
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    units = situation.get("spm_units", {})
    default = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
        simulation, "default_input_period", None
    )

    def entered(value):
        # An entry without a period is for the default one.
        dated = value if isinstance(value, dict) else {default: value}
        return any(
            amount is not None and (key is None or to_period(key).contains(period))
            for key, amount in dated.items()
        )

    entries = [entered(unit.get(name)) for unit in units.values()]
    if any(entries) and not all(entries) and spm_unit.count % len(entries) == 0:
        supplied = np.tile(entries, spm_unit.count // len(entries))
        computed = calculated_income(spm_unit, period, parameters)
        monthly = where(supplied, monthly, computed.astype(monthly.dtype))
    return monthly, supplied


class nh_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Hampshire Child Care Scholarship Program countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.NH
    reference = (
        "https://gc.nh.gov/rules/state_agencies/he-c6900.html",
        "https://gc.nh.gov/rsa/html/XII/167/167-78.htm",
        "https://gc.nh.gov/rsa/html/XII/167/167-80.htm",
    )

    def formula(spm_unit, period, parameters):
        return all_source_income(spm_unit, period, parameters)

    def formula_2024(spm_unit, period, parameters):
        return calculated_income(spm_unit, period, parameters)
