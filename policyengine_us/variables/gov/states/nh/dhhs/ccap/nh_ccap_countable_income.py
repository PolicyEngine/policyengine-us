from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.eligibility.nh_ccap_activity_eligible import (
    children_in_care,
    married_step_parent,
    reliable_ids,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.eligibility.nh_ccap_student_earnings_unsettled import (
    student_earnings_status,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_assistance_group_member import (
    assistance_group_member,
)


def all_source_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.nh.dhhs.ccap.income.countable_income
    return add(spm_unit, period, p.earned_sources + p.sources)


def excluded_relatives(person, period):
    # He-C 6910.06(c)(1) and (5). Trace two resident generations from
    # children receiving care. A parent of any such child still counts.
    year = period.this_year
    care = children_in_care(person, period)
    parents = linked_child_count(person, year, care) > 0
    grandparents = linked_child_count(person, year, parents) > 0
    # He-C 6910.03(al): a stepparent of a child in care is a parent too.
    step = married_step_parent(person, year)
    parents[step[care & (step >= 0)]] = True
    status = person("nh_ccap_caretaker_relative_status", year)
    caretaker = status == status.possible_values.EXCLUDED
    # He-C 6910.06(c)(5) counts a caretaker who also applies for an own child.
    raising = person("is_grandparent_raising_grandchild", year) & (
        status != status.possible_values.NOT_EXCLUDED
    )
    return ~parents & (
        raising | caretaker | (grandparents & reliable_ids(person, year))
    )


def annual_countable_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.nh.dhhs.ccap.income.countable_income
    person = spm_unit.members
    year = period.this_year
    dependent_student, _ = student_earnings_status(person, year, p)
    # He-C 6910.07(j): a partner outside the assistance group adds no income.
    uncounted = excluded_relatives(person, period) | ~assistance_group_member(
        person, year
    )
    cents = person("nh_ccap_employment_income_cents", year)
    exact = cents.astype(np.float64) / 100
    # Pool annual sources before prorating. Dividing each member's
    # float32 wages first can push an exact limit into the next step.
    annual = np.zeros(person.count, dtype=np.float64)
    ambiguous = np.zeros(person.count, dtype=bool)
    for source in p.earned_sources + p.sources:
        amount = person(source, year)
        excluded = uncounted | (dependent_student & (source in p.earned_sources))
        stored = amount.astype(np.float64)
        nearest = np.round(stored, 2)
        restored = where(nearest.astype(amount.dtype) == amount, nearest, stored)
        # Only use evidence that could have produced this very wage.
        collision = ((nearest - 0.01).astype(amount.dtype) == amount) | (
            (nearest + 0.01).astype(amount.dtype) == amount
        )
        if source == "employment_income":
            known = collision & (cents != -1) & (exact.astype(amount.dtype) == amount)
            restored = where(known, exact, restored)
            collision &= ~known
        ambiguous |= collision & ~excluded
        annual += where(excluded, 0, restored)
    return spm_unit.sum(annual), ~spm_unit.any(ambiguous)


def income_without_excluded_relatives(spm_unit, period, parameters):
    # A pupil's open kinship leaves only the pupil's wages open. He-C
    # 6910.06(c)(1) and (5) still leave out a known grandparent or caretaker.
    total = all_source_income(spm_unit, period, parameters)
    person = spm_unit.members
    relative = excluded_relatives(person, period)
    if not relative.any():
        return total
    p = parameters(period).gov.states.nh.dhhs.ccap.income.countable_income
    income = add(person, period, p.earned_sources + p.sources)
    counted = spm_unit.sum(where(relative, 0, income))
    return where(spm_unit.any(relative), counted, total)


def calculated_income(spm_unit, period, parameters):
    annual, _ = annual_countable_income(spm_unit, period, parameters)
    monthly = annual / MONTHS_IN_YEAR
    unsettled = spm_unit("nh_ccap_student_earnings_unsettled", period.this_year)
    if unsettled.any():
        return where(
            unsettled,
            income_without_excluded_relatives(spm_unit, period, parameters),
            monthly,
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
