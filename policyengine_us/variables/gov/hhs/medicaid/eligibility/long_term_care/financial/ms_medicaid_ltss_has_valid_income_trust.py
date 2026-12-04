from policyengine_us.model_api import *


class ms_medicaid_ltss_has_valid_income_trust(Variable):
    value_type = bool
    entity = Person
    label = "Has a valid Mississippi Medicaid Income Trust"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Caller-validated indicator that a Mississippi nursing-facility or "
        "ICF/IID institutional Medicaid applicant has an executed, Division-"
        "of-Medicaid-accepted Medicaid Income Trust under 23 Miss. Admin. "
        "Code Pt. 103, R. 5.17 and Pt. 105, R. 6.3(B)(2)(e), including "
        "satisfying R. 6.3(B)(2)(e)'s codified requirement that countable "
        "monthly income is strictly less than the private-pay rate of the "
        "facility in which the individual resides (codified rule governs over "
        "MS DOM Manual Ch. 500 p. 20's 'does not exceed' wording; see "
        "us-ms:medicaid-ltss-income-trust-private-pay-rate-strict-vs-inclusive). "
        "Under R. 5.17(C)(4) "
        "and Mississippi DOM Eligibility Policy and Procedures Manual "
        "Chapter 300 (p. 158), a resident with a valid Income Trust remains "
        "income-eligible in subsequent months even when $0 is retained in "
        "the trust (all income less authorized deductions paid directly to "
        "the facility) or only partial income above the cost of care is "
        "retained in the trust. Ignored for acute-care long-term "
        "hospitalization (medicaid_ltss_is_hospital_inpatient=True), where "
        "Income Trusts are disallowed under R. 5.17(B) and Pt. 105, "
        "R. 6.3(A)(2). Defaults to False."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/mississippi/23-Miss-Code-R-103-5.17",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=21",
        "https://medicaid.ms.gov/wp-content/uploads/2025/07/Chapter-300-Resources.-Entire-Section.-Revised-July-2025v2.pdf#page=158",
    )

    def formula(person, period, parameters):
        # A formula stops a prior-month validation from carrying into later months.
        return False
