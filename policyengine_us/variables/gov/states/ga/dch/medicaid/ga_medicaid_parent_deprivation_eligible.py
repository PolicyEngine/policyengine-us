from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
)


class ga_medicaid_parent_deprivation_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.GA
    label = "Georgia Medicaid caretaker of a child deprived of parental support"
    reference = (
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/GA/GA-13-0020-MM1.pdf#page=17",
        "https://www.law.cornell.edu/cfr/text/42/435.4",
    )

    def formula(person, period, parameters):
        return person("is_single_parent_household", period)

    def formula_2014(person, period, parameters):
        first, second = co_resident_parent_indices(person, period)
        has_ids = has_parent_ids(person, period)
        first_id = person("parent_1_id", period)
        second_id = person("parent_2_id", period)
        absent = ((first_id != 0) & (first < 0)) | (
            (second_id != 0) & (second_id != first_id) & (second < 0)
        )
        # Without reported links, the tax filers stand in for the child's parents.
        row = np.arange(person.count)
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period) & ~person(
            "is_tax_unit_dependent", period
        )
        first = where(has_ids, first, person.tax_unit.max(where(head, row, -1))).astype(
            int
        )
        second = where(
            has_ids, second, person.tax_unit.max(where(spouse, row, -1))
        ).astype(int)
        home = person.household.reference_entity.members_entity_id
        first = where(home[first] == home, first, -1)
        second = where(home[second] == home, second, -1)
        two_parents = (first >= 0) & (second >= 0)
        absent = absent | (
            ~two_parents
            & person.tax_unit.any(person("is_single_parent_household", period))
        )

        incapacitated = person("ga_medicaid_parent_is_incapacitated", period)
        incapacity = ((first >= 0) & incapacitated[first]) | (
            (second >= 0) & incapacitated[second]
        )
        maximum_hours = parameters(
            period
        ).gov.states.ga.dch.medicaid.parent.principal_earner_max_hours
        hours = person("monthly_hours_worked", period)
        usual_hours = (
            person("weekly_hours_worked", period) * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        )
        hours = where(hours > 0, hours, usual_hours)
        # An earner with no hours supplied has an unknown schedule.
        no_earnings = (person("employment_income", period) == 0) & (
            person("self_employment_income", period) == 0
        )
        under_limit = (hours <= maximum_hours) & ((hours > 0) | no_earnings)
        designated = person("ga_medicaid_principal_earner_id", period)
        person_id = person("person_id", period)
        # When both parents pass, their relative earnings cannot affect the result.
        unemployed = two_parents & (
            (under_limit[first] & under_limit[second])
            | (
                (designated != 0)
                & (
                    ((designated == person_id[first]) & under_limit[first])
                    | ((designated == person_id[second]) & under_limit[second])
                )
            )
        )
        child = person("is_medicaid_dependent_child", period)
        deprived_child = child & (absent | incapacity | unemployed)
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        cares_for_deprived_child = person.filled_array(False, dtype=bool)
        for member in household_member_indices(person):
            cares_for_deprived_child = cares_for_deprived_child | (
                (member >= 0) & (tax_unit[member] == tax_unit) & deprived_child[member]
            )
        return cares_for_deprived_child
