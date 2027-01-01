from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.is_federal_medicaid_immigration_status_eligible import (
    federal_medicaid_immigration_status_eligible,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    medicaid_income_eligible,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class ga_pathways_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.GA
    label = "Eligible for Georgia Pathways to Coverage"
    documentation = (
        "Compares the year's Medicaid income with the month's limit. Activity inputs "
        "represent verified or credited participation. Application, reporting "
        "deadlines, and individualized good-cause decisions are not inferred. From "
        "2027 the federal work requirement replaces Georgia's hours, and "
        "is_medicaid_eligible applies it. "
        "People who are pregnant or enrolled in Medicare don't qualify. Georgia must "
        "cover some former foster youth to age 26 in a group of their own (42 CFR "
        "435.150). The model has no input for Medicaid enrollment when foster care "
        "ended, so it tests them here instead. "
        "Ages, household size and the other groups are the year's unless entered by "
        "month."
    )
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2195/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2256/",
        "https://pathways.georgia.gov/hr-1-changes-pathways",
        "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ga-pthwys-to-cvrge-wftc-overlay-09252026.pdf#page=7",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ga.dch.medicaid.pathways
        if not p.in_effect:
            return person.filled_array(False)
        year = period.this_year
        medicaid = parameters(period).gov.hhs.medicaid.eligibility.categories
        age = person("age_in_month", period)
        adult = medicaid.adult.age_range.calc(age).astype(bool)
        size = person("medicaid_household_size", year)
        listed_limit = p.income_limit.calc(size)
        extra_people = max_(size - p.income_limit.thresholds[-1], 0)
        monthly_limit = listed_limit + extra_people * p.additional_person
        state_group = person.household("state_group_str", year)
        annual_fpg = fpg(size, state_group, year, parameters)
        # Not modeled: Georgia budgets the month's expected income (section 2195).
        income_eligible = medicaid_income_eligible(
            person, year, parameters, monthly_limit * MONTHS_IN_YEAR / annual_fpg
        )
        activity = person("ga_pathways_activity_hours", period) >= p.required_hours
        caregiver = (p.caregiver_child_age_limit > 0) & person(
            "ga_pathways_caregiver_qualifies", period
        )
        other_categories = [
            category
            for category in medicaid.covered
            if category
            not in {
                "is_medicaid_1115_mec_adult",
                "is_medically_needy_for_medicaid",
            }
        ]
        # The final medically needy category also checks demonstration coverage.
        # Its underlying eligibility criteria can be checked before assigning either.
        if "is_medically_needy_for_medicaid" in medicaid.covered:
            other_categories.append("meets_medicaid_medically_needy_limits")
        otherwise_eligible = add(person, year, other_categories) > 0
        # Someone can hold Part A alone, or be entered as holding Part B alone.
        # An enrollment entered for somebody else sets a blank one to false
        # (policyengine-core issue 810), so eligibility with take-up counts too.
        on_medicare = (
            person("medicare_enrolled", year)
            | person("medicare_part_b_enrolled", year)
            | (
                person("is_medicare_eligible", year)
                & person("takes_up_medicare_if_eligible", year)
            )
        )
        return (
            adult
            & income_eligible
            & (activity | caregiver)
            & ~otherwise_eligible
            & ~person("is_pregnant", year)
            & ~on_medicare
            & federal_medicaid_immigration_status_eligible(person, period, parameters)
            & ~person("is_incarcerated", period)
        )
