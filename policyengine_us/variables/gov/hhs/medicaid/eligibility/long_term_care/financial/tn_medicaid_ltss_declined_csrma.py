from policyengine_us.model_api import *


class tn_medicaid_ltss_declined_csrma(Variable):
    value_type = float
    entity = Person
    label = "Tennessee Medicaid LTSS declined community spouse resource allowance"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Dollar amount of the calculated Community Spouse Resource "
        "Maintenance Allowance (CSRMA) voluntarily declined by the "
        "community spouse in Tennessee (for example, to preserve the "
        "community spouse's own needs-based assistance) under Tenn. Comp. "
        "R. & Regs. 1200-13-20-.08(5)(m)4 and TennCare Resource Assessment "
        "Policy 125.015 § 5.b. Under the federal statute-first rule "
        "(42 USC 1396r-5(c)(2)(B); conflict "
        "us-tn:medicaid-ltss-declined-csrma-initial-attribution), declining "
        "the CSRMA does not reduce the statutory CSRA protected at initial "
        "eligibility; during continuing eligibility, any declined portion "
        "reduces the maximum applicant-held CSRA awaiting transfer under "
        "42 USC 1396r-5(f)(1). Defaults to zero each month."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#c_2_B",
        "https://www.tn.gov/content/dam/tn/tenncare/documents/ResourceAssessment.pdf#page=5",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
    )

    def formula(person, period, parameters):
        return 0
