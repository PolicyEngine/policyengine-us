from policyengine_us.model_api import *


class ar_medicaid_medically_needy_caretaker(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.AR
    label = "In the Arkansas medically needy parent or caretaker group"
    documentation = (
        "Arkansas adopted its mandatory parent group's definition for "
        "medically needy caretakers in August 2026. A child no longer "
        "has to be deprived of parental support."
    )
    reference = (
        "https://www.medicaid.gov/medicaid/spa/downloads/AR-26-0009.pdf#page=79",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/AR/AR-13-15-MM1.pdf#page=12",
        # PDF pages 415-418
        "https://humanservices.arkansas.gov/wp-content/uploads/MS-Policy-9.26.pdf#page=415",
    )

    def formula(person, period, parameters):
        groups = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories
        year = period.this_year
        if groups.caretaker_relative.requires_deprivation.AR:
            return person("is_medically_needy_caretaker_for_medicaid", year)
        return groups.parent.AR & person(
            "is_medicaid_caretaker_of_dependent_child", year
        )
