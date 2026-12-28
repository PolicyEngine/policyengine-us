from policyengine_us.model_api import *


class medicaid_child_has_other_coverage(Variable):
    value_type = bool
    entity = Person
    label = "Child has coverage that rules out the Medicaid uninsured children group"
    definition_period = YEAR
    documentation = (
        "Employer, Marketplace or other direct-purchase coverage. The optional "
        "targeted low-income children group takes only children without a group "
        "health plan or health insurance coverage, so a child with such coverage "
        "faces the state's ordinary children's income limit. Medicaid itself and "
        "public coverage such as Medicare or TRICARE do not count here."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.4",
        "https://www.ecfr.gov/current/title-42/section-457.310#p-457.310(b)(2)",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.optional_targeted_low_income_child
        return add(person, period, p.disqualifying_coverage) > 0
