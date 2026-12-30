from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent.is_parent_for_medicaid_nfc import (
    cares_for_deprived_child,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_member_indices,
)


def works_below_limit(person, period, usual, limit):
    hours = person("medicaid_parent_work_hours", period)
    return where(hours >= 0, hours, usual) < limit


def expecting_parents(person, period, ground, start):
    # 345-1. A pregnancy supplies the dependent child only when there
    # is no other qualifying child. Never invent a child person.
    # The annual pregnancy flag does not date a trimester. Require a
    # report in the benefit month so month eight cannot repeat indefinitely.
    if not has_input_for_period(person.simulation, "current_pregnancy_month", period):
        return False
    year = period.this_year
    third = person("is_pregnant", year) & (
        person("current_pregnancy_month", period) >= start
    )
    if not third.any():
        return False
    third &= ~person.household.any(person("is_medicaid_dependent_child", year))
    spouse = medicaid_established_spouse_indices(person, year)
    other = spouse.copy()
    # 404-1(5). Only the acknowledged unmarried father in the home
    # can qualify through this pregnancy. Keep the two budgets separate.
    father = person("ut_medicaid_acknowledged_father_id", period)
    if (third & (father > 0)).any():
        ids = person("person_id", year)
        for member in household_member_indices(person):
            match = (member >= 0) & (father > 0) & (ids[member] == father)
            other = np.where((spouse < 0) & match & (ids != father), member, other)
    # An absent parent, incapacity or underemployment of either parent
    # establishes deprivation. With no link, assume a single applicant.
    eligible = third & ((other < 0) | ground | ground[other])
    partner = np.zeros(person.count, dtype=bool)
    partner[other[eligible & (other >= 0)]] = True
    return eligible | partner


class ut_medicaid_deprived_child_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.UT
    label = "Utah Medicaid caretaker of a child deprived of support"
    documentation = (
        "Applies to Utah's regular parent and family medically needy groups. "
        "Report current_pregnancy_month each month in the third trimester. "
        "Disability or blindness proxies incapacity and usual weekly hours "
        "stand in for missing monthly work reports."
    )
    reference = (
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345_Parents_and_Caretaker_Relatives_Category.htm",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345-1_Age_of_a_Dependent_Child_for_Family_Medicaid_.htm",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345-2_Deprivation_of_Support.htm",
        "https://oepmanuals.dhhs.utah.gov/400_Income_and_Household_Requirments/404-1_Parents_and_Caretaker_Relatives_Medically_Needy_Household_Composition.htm",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.parent.deprivation
        year = period.this_year
        usual = person("weekly_hours_worked", year) * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        limit = p.unemployed_parent_hours
        low = works_below_limit(person, period, usual, limit)
        if p.ut_prior_months:
            # 345-2 B.4.a. The same parent must be below the limit
            # in both preceding months and the following month.
            brief = works_below_limit(person, period.offset(1), usual, limit)
            for i in range(1, p.ut_prior_months + 1):
                brief &= works_below_limit(person, period.offset(-i), usual, limit)
            low |= brief
        ground = low | any_(
            person, year, ["is_disabled", "is_blind", "is_ssi_disabled"]
        )
        parent = person("is_medicaid_caretaker_of_dependent_child", year)
        eligible = parent & cares_for_deprived_child(person, year, ground)
        if p.ut_third_trimester_month:
            eligible |= expecting_parents(
                person, period, ground, p.ut_third_trimester_month
            )
        return eligible
