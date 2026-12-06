from policyengine_us.model_api import *


class md_medicaid_ltss_court_ordered_spousal_support(Variable):
    value_type = float
    entity = Person
    label = "Maryland court-ordered spousal support floor for CSMA"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly court-ordered support for the community spouse establishing "
        "a statutory floor for the Community Spouse Monthly Income Allowance "
        "under 42 U.S.C. § 1396r-5(d)(5) and COMAR 10.09.24.10-1C(3)(b) "
        "(subject to the actual-availability cap in "
        "md_medicaid_ltss_income_made_available_to_spouse). A monthly formula "
        "resets this input to 0 in unspecified months."
    )
    reference = (
        "https://uscode.house.gov/us/usc/119-120/t42/s1396r-5/",
        "https://regs.maryland.gov/us/md/exec/comar/10.09.24.10-1",
    )

    def formula(person, period, parameters):
        return 0
