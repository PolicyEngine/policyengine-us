from policyengine_us.model_api import *


class ky_medicaid_ltss_is_icf_iid(Variable):
    value_type = bool
    entity = Person
    label = "Kentucky institutional applicant is seeking ICF/IID coverage"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Kentucky institutional Medicaid applicant is seeking "
        "Intermediate Care Facility for Individuals with Intellectual "
        "Disabilities (ICF/IID) coverage rather than nursing-facility care. "
        "Under 907 KAR 20:005 section 1(3)(c)3, Kentucky compares ICF/IID "
        "income against the cost of care when gross income exceeds 300% of "
        "the SSI benefit amount rather than capping eligibility at the 300% "
        "special income limit; because the cost-of-care pathway is unmodeled, "
        "medicaid_ltss_financial_pathway conservatively fails closed to "
        "UNMODELED for all flagged ICF/IID applicants. Defaults to false "
        "each month."
    )
    reference = "https://apps.legislature.ky.gov/law/kar/titles/907/020/005/"

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return False
