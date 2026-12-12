from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.is_federal_medicaid_immigration_status_eligible import (
    meets_federal_medicaid_immigration_test,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class ga_pathways_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.GA
    label = "Eligible for Georgia Pathways to Coverage"
    documentation = (
        "Monthly eligibility uses average annual Medicaid MAGI and household size. "
        "Activity inputs represent verified or credited participation. Application, "
        "reporting deadlines, and individualized good-cause decisions are not inferred."
    )
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2195/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2256/",
        "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ga-pthwys-to-cvrge-wftc-overlay-09252026.pdf#page=7",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ga.dch.medicaid.pathways
        if not p.in_effect:
            return person.filled_array(False)
        year = period.this_year
        medicaid = parameters(period).gov.hhs.medicaid.eligibility.categories
        age = person("monthly_age", period)
        adult = medicaid.adult.age_range.calc(age).astype(bool)
        size = person("medicaid_household_size", year)
        listed_limit = p.income_limit.calc(size)
        extra_people = max_(size - p.income_limit.thresholds[-1], 0)
        monthly_limit = listed_limit + extra_people * p.additional_person
        annual_fpg = fpg(
            size, person.household("state_group_str", year), year, parameters
        )
        income_level = person("medicaid_income_level", year)
        income_limit = np.asarray(
            monthly_limit * MONTHS_IN_YEAR / annual_fpg, dtype=income_level.dtype
        )
        activity = person("ga_pathways_activity_hours", period) >= p.required_hours
        caregiver = (p.caregiver_child_age_limit > 0) & person(
            "ga_pathways_caregiver_qualifies", period
        )
        other_categories = [
            category
            for category in medicaid.covered
            if category
            not in {"is_medicaid_1115_mec_adult", "is_medically_needy_for_medicaid"}
        ]
        # The final medically needy category also checks demonstration coverage.
        # Its underlying eligibility criteria can be checked before assigning either.
        if "is_medically_needy_for_medicaid" in medicaid.covered:
            other_categories.append("meets_medicaid_medically_needy_requirements")
        otherwise_eligible = add(person, year, other_categories) > 0
        return (
            adult
            & (income_level <= income_limit)
            & (activity | caregiver)
            & ~otherwise_eligible
            & meets_federal_medicaid_immigration_test(person, period, parameters)
            & ~person("is_incarcerated", period)
        )
