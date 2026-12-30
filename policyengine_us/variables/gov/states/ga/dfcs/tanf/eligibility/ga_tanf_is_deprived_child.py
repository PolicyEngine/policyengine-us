from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.eligibility._deprivation import (
    child_parents,
    unnamed_second_parent,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    truncate_monthly_amount,
)


def _recent_earnings(person, period, months):
    # Section 1319 includes the application month. Use current monthly
    # earnings for earlier months without reported TANF earnings. Annual
    # earnings from the prior year are not read, because a simulation with
    # only current-year inputs would read them as zero.
    variable = "ga_tanf_gross_earned_income"
    current = person(variable, period)
    total = current
    for offset in range(1, months):
        month = period.offset(-offset)
        # Another person's entry leaves this person's current earnings in place.
        entered = reported(person, variable, month) | reported(
            person, "tanf_gross_earned_income", month
        )
        if np.any(entered):
            total = total + where(entered, person(variable, month), current)
        else:
            total = total + current
    # Restore cent precision after summing the monthly float32 amounts.
    return truncate_monthly_amount(total)


class ga_tanf_is_deprived_child(Variable):
    value_type = bool
    entity = Person
    label = "Georgia TANF dependent child who meets the deprivation requirement"
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1315/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1318/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1319/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1710/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1740/",
        "https://dfcs.georgia.gov/document/document/georgias-tanf-state-plan-renewal-fy2026pdf/download#page=27",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.deprivation
        year = period.this_year
        # Test every dependent child already born, including a child who
        # receives SSI.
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
        applicant = status == status.possible_values.ASYLUM_APPLICANT
        authorized = (status != status.possible_values.UNDOCUMENTED) & (
            ~applicant | person("has_asylum_application_employment_authorization", year)
        )
        connected = authorized & (works_enough | earned_enough | receives_benefits)

        # Section 1315 tests each child's own parents, including parents
        # outside the assistance unit.
        qualifies = incapacitated | connected
        parent_qualifies = np.zeros(person.count, dtype=bool)
        for row, is_parent in child_parents(person, year):
            parent_qualifies = parent_qualifies | (is_parent & qualifies[row])
        # Section 1319 asks for "either parent", so also one no entry names.
        second, found = unnamed_second_parent(person, year)
        parent_qualifies = parent_qualifies | (
            found & qualifies[second] & ~child[second]
        )
        both_home = person("ga_tanf_lives_with_both_parents", year)

        # Sections 1710 and 1740 require reassessment at renewal and when
        # an absent parent returns, even for an enrolled family.
        return dependent_child & (~both_home | parent_qualifies)
