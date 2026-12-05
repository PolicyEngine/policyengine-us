from policyengine_us.model_api import *


class la_medicaid_ltss_medicare_snf_full_month_coinsurance(Variable):
    value_type = bool
    entity = Person
    label = "Louisiana nursing-facility resident on Medicare SNF coinsurance all month"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Louisiana nursing-facility resident is covered by "
        "Medicare SNF coinsurance for the entire calendar month. Under "
        "La. Admin. Code tit. 50, § III-2313(B)(3) and LDH H-1041, "
        "projected facility care cannot establish LTC Spend-Down Medically "
        "Needy eligibility for full-month Medicare SNF coinsurance cases "
        "(which route to a separate incurred-expense spenddown), so over-cap "
        "applicants with this flag fail closed as UNMODELED. A monthly "
        "formula resets this input to False in unspecified months."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2313",
        "https://ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/H-1040.pdf#page=1",
    )

    def formula(person, period, parameters):
        return False
