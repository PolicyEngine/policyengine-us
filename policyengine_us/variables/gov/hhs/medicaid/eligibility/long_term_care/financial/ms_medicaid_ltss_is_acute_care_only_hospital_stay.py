from policyengine_us.model_api import *


class ms_medicaid_ltss_is_acute_care_only_hospital_stay(Variable):
    value_type = bool
    entity = Person
    label = "Mississippi hospital stay is acute-care-only (not swing-bed LTSS)"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Mississippi hospital inpatient "
        "(medicaid_ltss_is_hospital_inpatient=True) is receiving acute-care-"
        "only long-term hospitalization rather than hospital swing-bed "
        "long-term care services. Under Mississippi DOM Eligibility Policy "
        "and Procedures Manual Ch. 500 § 500.12 (Revised July 2025, p. 101), "
        "23 Miss. Admin. Code Pt. 103, R. 5.17(B), and "
        "Pt. 105, R. 6.3(A)(2), hospital swing-bed services are covered on "
        "long-term care terms (subject to the $752,000 home-equity payment "
        "bar and eligible for Medicaid Income Trusts), whereas acute-care-"
        "only long-term hospitalization is exempt from the home-equity bar "
        "and ineligible for Medicaid Income Trusts. Defaults to False each "
        "month."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396p#f_1",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=20",
        "https://www.medicaid.ms.gov/sites/dom/files/Eligibility%20Manual/Chapter%20500%20Institutional%20Eligibility%20and%20Budgeting.%20Revised%20July%202025.pdf#page=101",
    )

    def formula(person, period, parameters):
        return False
