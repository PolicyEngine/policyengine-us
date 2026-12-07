from policyengine_us.model_api import *


class md_medicaid_ltss_family_allowance(Variable):
    value_type = float
    entity = Person
    label = "Maryland institutional family maintenance allowance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly family allowance deducted when computing available income "
        "under COMAR 10.09.24.10D(2)(d), COMAR 10.09.24.10-1C(3)(c), and "
        "42 U.S.C. § 1396r-5(d)(1)(C) (dependent family members living with "
        "the community spouse or unmarried children under age 21 living at "
        "home when there is no community spouse). A monthly formula resets "
        "this input to 0 in unspecified months."
    )
    reference = (
        "https://regs.maryland.gov/us/md/exec/comar/10.09.24.10",
        "https://regs.maryland.gov/us/md/exec/comar/10.09.24.10-1",
    )

    def formula(person, period, parameters):
        return 0
