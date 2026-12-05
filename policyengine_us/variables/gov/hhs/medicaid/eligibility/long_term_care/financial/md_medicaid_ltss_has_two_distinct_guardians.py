from policyengine_us.model_api import *


class md_medicaid_ltss_has_two_distinct_guardians(Variable):
    value_type = bool
    entity = Person
    label = "Maryland applicant has two distinct court-appointed guardians"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when two different individuals serve as guardian of the person "
        "and guardian of the property for a Maryland institutional Medicaid "
        "applicant under Md. Health-General § 15-122.3, Approved SPA "
        "MD-16-0003 (p. 6), and COMAR 10.09.24.10D(3)(d), raising the "
        "monthly guardianship fee PNA addition cap from $50 (single guardian "
        "of person, property, or both) to $100. Defaults to False (capped at "
        "$50) and resets to False in unspecified months."
    )
    reference = (
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/ghg/15-122.3.pdf#page=2",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/MD/MD-16-0003.pdf#page=6",
        "https://dsd.maryland.gov/regulations/Pages/10.09.24.10.aspx",
    )

    def formula(person, period, parameters):
        return False
