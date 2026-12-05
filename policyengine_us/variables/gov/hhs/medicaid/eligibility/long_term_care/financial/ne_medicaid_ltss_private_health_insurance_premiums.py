from policyengine_us.model_api import *


class ne_medicaid_ltss_private_health_insurance_premiums(Variable):
    value_type = float
    entity = Person
    label = "Nebraska Medicaid LTSS private health insurance premiums"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly amount paid by the client or a financially responsible "
        "relative for qualifying private health insurance premiums covering "
        "medical services or treatments (excluding Medicare premiums and "
        "income-producing indemnity policies) under 477 Neb. Admin. Code "
        "ch. 22 § 005.03(B) and Approved SPA NE-19-0005 p. 56. Deducted from "
        "countable income in Nebraska's categorical ABD (100% FPL) income "
        "test and from Share of Cost for medically needy applicants (do not "
        "double-report amounts entered here in medicaid_ltss_medically_needy_expenses). "
        "A monthly formula resets this input to 0 in unspecified months."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/nebraska/477-Neb-Admin-Code-ch-22-SS-005",
        "https://dhhs.ne.gov/Medicaid%20State%20Plan/NE%2019-0005%20Eligibility%20Disregards.pdf#page=56",
    )

    def formula(person, period, parameters):
        return 0
