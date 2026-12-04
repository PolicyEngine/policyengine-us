from policyengine_us.model_api import *


class ok_medicaid_ltss_is_month_of_separation_from_parents(Variable):
    value_type = bool
    entity = Person
    label = "Oklahoma minor is in the month of separation from parental home"
    definition_period = MONTH
    default_value = True
    documentation = (
        "Indicator that an unmarried Oklahoma minor under age 18 entering an "
        "institutional long-term care facility (nursing facility or ICF/IID) "
        "outside TEFRA is in the calendar month of separation from the parental "
        "home. Under Okla. Admin. Code §§ 317:35-9-65 and 317:35-7-36, parental "
        "income and resources are deemed available through the month of "
        "separation (unmodeled, failing closed to UNMODELED). Set False for "
        "post-separation months, delayed initial applications in later months, "
        "or children who were not living in a parental household. Defaults to "
        "True so initial separation-month minor admissions fail closed."
    )
    reference = (
        "https://oklahoma.gov/ohca/policies-and-rules/xpolicy/medical-assistance-for-adults-and-children-eligibility/icf-iid--hcbw-iid--and-individuals-age-65-or-older-in-mental-hea/determination-of-financial-eligibilitys/general-financial-eligibility-requirements-for-icf-mr-hcbw-mr-and-individuals-age-65-or-older-in-mental-health-hospitals.html",
        "https://oklahoma.gov/ohca/policies-and-rules/xpolicy/medical-assistance-for-adults-and-children-eligibility/medical-services/determination-of-eligibility-for-medical-services/financial-eligibility-of-individuals-categorically-related-to-ab.html",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return True
