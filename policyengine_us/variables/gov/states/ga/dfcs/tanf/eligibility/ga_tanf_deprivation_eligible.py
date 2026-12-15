from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    truncate_monthly_amount,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    unlinked_parent,
)


def _child_meets_deprivation_test(person, year, qualifies):
    """Section 1315 tests each child's own parents, including non-AU parents."""
    unit = person.spm_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    both_home = (
        (first >= 0) & (second >= 0) & (unit[first] == unit) & (unit[second] == unit)
    )
    linked_passes = ~both_home | qualifies[first] | qualifies[second]

    # For a child without IDs, use reported parents on the child's return.
    # With no parent information, the head and spouse stand in.
    reported = person.spm_unit.any(person("is_parent", year))
    proxy = unlinked_parent(person, year) | (
        ~reported & person("is_tax_unit_head_or_spouse", year)
    )
    count = np.zeros(person.count, dtype=int)
    any_qualifies = np.zeros(person.count, dtype=bool)
    for row in group_member_indices(person.tax_unit):
        parent = (row >= 0) & (unit[row] == unit) & proxy[row]
        count = count + parent
        any_qualifies = any_qualifies | (parent & qualifies[row])
    return where(
        has_parent_ids(person, year), linked_passes, (count < 2) | any_qualifies
    )


def _recent_earnings(person, period, months):
    # Section 1319 includes the application month. Use current monthly
    # earnings for earlier months without reported TANF earnings.
    variable = "ga_tanf_gross_earned_income"
    current = person(variable, period)
    total = current
    for offset in range(1, months):
        month = period.offset(-offset)
        if has_input_for_period(person.simulation, variable, month) or (
            has_input_for_period(person.simulation, "tanf_gross_earned_income", month)
        ):
            total = total + person(variable, month)
        else:
            total = total + current
    # Restore cent precision after summing the monthly float32 amounts.
    return truncate_monthly_amount(total)


class ga_tanf_deprivation_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets the Georgia TANF deprivation requirement"
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1205/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1315/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1318/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1319/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1630/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1710/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1740/",
        "https://dfcs.georgia.gov/document/document/georgias-tanf-state-plan-renewal-fy2026pdf/download#page=27",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.deprivation
        person = spm_unit.members
        year = period.this_year
        # Sections 1205 and 1630 treat a pregnancy-only case separately.
        # Test the parents of dependent children already born, including
        # children who receive SSI. Pregnancy does not exempt a sibling.
        child = person("ga_tanf_is_child", period)
        dependent_child = child & person("ga_tanf_child_age_eligible", period)

        # Section 1318. Age-based SSI alone does not show incapacity.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        disability_ssi = receives_ssi & (
            ~person("is_ssi_aged", year) | person("is_ssi_disabled", year)
        )
        va_disability = (person("veterans_benefits", period) > 0) & (
            person("is_fully_disabled_service_connected_veteran", year)
            | person(
                "is_va_100_percent_permanent_service_connected_disabled_veteran", year
            )
        )
        incapacitated = (
            person("is_disabled", year)
            | disability_ssi
            | va_disability
            | np.logical_or.reduce(
                [person(name, period) > 0 for name in p.incapacity.benefits]
            )
        )

        # Section 1319. Current weekly hours and annual benefit receipts
        # approximate the work and benefit histories absent from the model.
        recent = p.recent_connection
        works_enough = person("weekly_hours_worked", year) >= recent.weekly_hours
        earnings = _recent_earnings(person, period, recent.earnings.months)
        earned_enough = earnings >= recent.earnings.amount
        receives_benefits = np.logical_or.reduce(
            [person(name, period) > 0 for name in recent.benefits]
        )
        # Chart 1319.1. Use immigration status as a proxy for work authorization.
        status = person("immigration_status", year)
        authorized = status != status.possible_values.UNDOCUMENTED
        connected = authorized & (works_enough | earned_enough | receives_benefits)

        # Sections 1710 and 1740 require reassessment at renewal and when
        # an absent parent returns, even for an enrolled family.
        deprived = _child_meets_deprivation_test(
            person, year, incapacitated | connected
        )
        return ~spm_unit.any(dependent_child & ~deprived)
