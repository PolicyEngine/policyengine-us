from policyengine_us.model_api import *


class is_deemed_newborn_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid deemed newborn"
    documentation = (
        "A child whose mother was eligible for and received Medicaid services "
        "for the date of birth stays eligible for Medicaid until age one. "
        "Household income, household composition and other health coverage do "
        "not matter. mother_had_medicaid_at_birth says which coverage counts. "
        "The model tests Medicaid by "
        "the year, so the group does not cover the year in which age is entered "
        "as one. is_medicaid_eligible still applies the immigration status test, "
        "which a child born in the United States meets as a citizen."
    )
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec435-117.pdf",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-4-02",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.deemed_newborn
        under_age_limit = person("age", period) < p.age_limit
        return under_age_limit & person("mother_had_medicaid_at_birth", period)
