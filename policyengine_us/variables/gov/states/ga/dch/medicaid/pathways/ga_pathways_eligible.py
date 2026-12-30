from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent.is_parent_for_medicaid_fc import (
    meets_parent_income_test,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.is_federal_medicaid_immigration_status_eligible import (
    federal_medicaid_immigration_status_eligible,
)


class ga_pathways_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.GA
    label = "Eligible for Georgia Pathways to Coverage"
    documentation = (
        "Monthly eligibility uses prospectively budgeted Medicaid household MAGI. "
        "Activity inputs represent verified or credited participation. Application, "
        "reporting deadlines, and individualized good-cause decisions are not inferred. "
        "People who are pregnant or enrolled in Medicare don't qualify. The reported "
        "monthly income reaches this test and the parent group only: the pregnancy "
        "group reads annual income, so a pregnant applicant with a low month but a "
        "high year is in neither. Georgia must cover some former foster youth to age "
        "26 in a group of their own (42 CFR 435.150). The model has no input for "
        "Medicaid enrollment when foster care ended, so it tests them here instead. "
        "Ages, household size and the other groups are the year's unless entered by "
        "month."
    )
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2162/",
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
        income = person("ga_pathways_monthly_household_income", period)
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
                "is_parent_for_medicaid",
            }
        ]
        # The final medically needy category also checks demonstration coverage.
        # Its underlying eligibility criteria can be checked before assigning either.
        if "is_medically_needy_for_medicaid" in medicaid.covered:
            other_categories.append("meets_medicaid_medically_needy_limits")
        otherwise_eligible = add(person, year, other_categories) > 0
        if "is_parent_for_medicaid" in medicaid.covered:
            # The annual parent category already uses December's budget.
            if period == year.get_subperiods(MONTH)[-1] or has_input_for_period(
                person.simulation, "is_parent_for_medicaid", year
            ):
                parent = person("is_parent_for_medicaid", year)
            else:
                parent = person(
                    "is_parent_for_medicaid_nfc", year
                ) & meets_parent_income_test(person, period, parameters)
            otherwise_eligible = otherwise_eligible | parent
        # Someone can hold Part A alone, or be entered as holding Part B alone.
        on_medicare = person("medicare_enrolled", year) | person(
            "medicare_part_b_enrolled", year
        )
        return (
            adult
            & (income <= monthly_limit)
            & (activity | caregiver)
            & ~otherwise_eligible
            & ~person("is_pregnant", year)
            & ~on_medicare
            & federal_medicaid_immigration_status_eligible(person, period, parameters)
            & ~person("is_incarcerated", period)
        )
