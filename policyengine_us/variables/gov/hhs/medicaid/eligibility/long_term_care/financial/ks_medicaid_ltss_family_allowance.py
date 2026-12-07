from policyengine_us.model_api import *


class ks_medicaid_ltss_family_allowance(Variable):
    value_type = float
    entity = Person
    label = "Kansas Medicaid LTSS dependent family allowance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly dependent family member income allowance deducted in Kansas "
        "institutional client obligation budgeting under K.A.R. 129-6-54(d)(2) "
        "and K.A.R. 129-6-106(k)(3) (post-eligibility / final institutional "
        "determination; not deducted from the federal 300% gross cap). A "
        "monthly formula resets this input to 0 in unspecified months."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-129-6-54",
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-129-6-106",
    )

    def formula(person, period, parameters):
        return 0
