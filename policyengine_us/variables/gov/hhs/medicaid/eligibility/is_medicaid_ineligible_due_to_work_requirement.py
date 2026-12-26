from policyengine_us.model_api import *


class is_medicaid_ineligible_due_to_work_requirement(Variable):
    value_type = bool
    entity = Person
    label = "Ineligible for Medicaid due to a work requirement"
    definition_period = YEAR
    reference = "https://www.congress.gov/bill/119th-congress/house-bill/1/text"

    def formula(person, period, parameters):
        barred = person("medicaid_work_requirement_blocks_ordinary_coverage", period)
        return barred & (person("medicaid_transitional_coverage_fraction", period) == 0)


class medicaid_work_requirement_blocks_ordinary_coverage(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid work requirement bars coverage outside reported family months"
    definition_period = YEAR
    reference = "https://www.congress.gov/bill/119th-congress/house-bill/1/text"

    def formula(person, period, parameters):
        federal_applies = person("is_medicaid_work_requirement_in_effect", period)
        has_federal_work_requirement = federal_applies.any()
        ar_p = parameters(period).gov.states.ar.dhs.medicaid.work_requirements
        if not has_federal_work_requirement and not ar_p.applies:
            return False

        category = person("medicaid_category", period)
        federal_medicaid_eligible = (
            category != category.possible_values.NONE
        ) & person("is_medicaid_immigration_status_eligible", period)

        federal_barred = False
        if has_federal_work_requirement:
            applicable_adult = person(
                "is_medicaid_work_requirement_applicable_adult", period
            )
            work_requirement_eligible = person(
                "medicaid_work_requirement_eligible", period
            )
            federal_barred = (
                federal_applies
                & federal_medicaid_eligible
                & applicable_adult
                & ~work_requirement_eligible
            )

        ar_barred = False
        if ar_p.applies:
            in_ar = person.household("state_code_str", period) == "AR"
            ar_barred = (
                in_ar
                & federal_medicaid_eligible
                & ~person("ar_medicaid_work_requirement_eligible", period)
            )

        return federal_barred | ar_barred
