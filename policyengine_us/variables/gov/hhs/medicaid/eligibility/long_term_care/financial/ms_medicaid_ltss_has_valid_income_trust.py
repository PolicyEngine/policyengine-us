from policyengine_us.model_api import *


class ms_medicaid_ltss_has_valid_income_trust(Variable):
    value_type = bool
    entity = Person
    label = "Has a valid Mississippi Medicaid Income Trust"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Caller-validated indicator that a Mississippi nursing-facility or "
        "ICF/IID institutional Medicaid applicant has an executed, active, "
        "unterminated Division-of-Medicaid-accepted Medicaid Income Trust "
        "valid for the current month under 23 Miss. Admin. Code Pt. 103, "
        "R. 5.17 and Pt. 105, R. 6.3(B)(2)(e) & R. 7.4, including "
        "satisfying R. 6.3(B)(2)(e)'s codified requirement that countable "
        "monthly income is strictly less than the private-pay rate of the "
        "facility in which the individual resides (codified rule governs over "
        "MS DOM Manual Ch. 500 p. 20's 'does not exceed' wording; see "
        "us-ms:medicaid-ltss-income-trust-private-pay-rate-strict-vs-inclusive). "
        "Callers must confirm current-month trust validity before setting "
        "True: while Pt. 105, R. 7.4 requires an Income Trust when income "
        "equals or exceeds 300% of the SSI FBR, Pt. 105, R. 6.3(B)(2)(e) "
        "and Pt. 103, R. 5.17(C)(6) (mirrored in DOM's model trust p. 2) "
        "use 'exceeds' / terminate the trust once income no longer exceeds "
        "the cap, so callers must only set True at exact 300% when DOM "
        "recognizes an active, unterminated trust for that month. "
        "Under R. 5.17(C)(4) "
        "and Mississippi DOM Eligibility Policy and Procedures Manual "
        "Chapter 300 (p. 158), a resident with a valid Income Trust remains "
        "income-eligible in subsequent months even when $0 is retained in "
        "the trust (all income less authorized deductions paid directly to "
        "the facility) or only partial income above the cost of care is "
        "retained in the trust. Ignored for acute-care-only long-term "
        "hospitalization (medicaid_ltss_is_hospital_inpatient=True and "
        "ms_medicaid_ltss_is_acute_care_only_hospital_stay=True), where "
        "Income Trusts are disallowed under R. 5.17(B) and Pt. 105, "
        "R. 6.3(A)(2); hospital swing-bed LTSS stays under MS DOM "
        "Eligibility Manual Ch. 500 § 500.12 (Revised July 2025, p. 101) "
        "remain eligible for Income Trusts. "
        "Defaults to False."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/mississippi/23-Miss-Code-R-103-5.17",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=21",
        "https://medicaid.ms.gov/wp-content/uploads/2025/07/Chapter-300-Resources.-Entire-Section.-Revised-July-2025v2.pdf#page=158",
    )

    def formula(person, period, parameters):
        # A formula stops a prior-month validation from carrying into later months.
        return False
