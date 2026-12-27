from policyengine_us.model_api import *


class is_medicaid_work_requirement_applicable_adult(Variable):
    value_type = bool
    entity = Person
    label = "Adult subject to Medicaid work requirements"
    definition_period = YEAR
    reference = (
        "https://www.congress.gov/bill/119th-congress/house-bill/1/text",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/cib12082025.pdf",
        "https://www.ecfr.gov/current/title-42/section-435.551",
        "https://nyhealthaccess.org/entry/264/",
    )

    def formula(person, period, parameters):
        category = person("medicaid_category", period)
        adult_group = (category == category.possible_values.ADULT) | (
            category == category.possible_values.SECTION_1115_MEC_ADULT
        )
        # 42 CFR 435.551 covers federal adult groups. New York funds
        # its own coverage for people outside federal Medicaid.
        ny_state_funded_only = person(
            "is_ny_medicaid_immigration_status_eligible", period
        ) & ~person("is_federal_medicaid_immigration_status_eligible", period)
        return adult_group & ~ny_state_funded_only
