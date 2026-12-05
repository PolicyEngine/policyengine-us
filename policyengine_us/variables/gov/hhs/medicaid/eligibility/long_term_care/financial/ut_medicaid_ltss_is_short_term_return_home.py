from policyengine_us.model_api import *


class ut_medicaid_ltss_is_short_term_return_home(Variable):
    value_type = bool
    entity = Person
    label = "Utah Medicaid LTSS physician-verified <=6-month return home"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Whether a physician has verified that the Utah institutional resident "
        "is expected to return home within 6 months and either has no spouse "
        "or the spouse is also institutionalized (Utah Admin. Code "
        "R414-304-11(14); DHHS Manual § 431-8 & Table II-A). When True "
        "(and no community spouse), substitutes the $382 one-person Basic "
        "Maintenance Standard (BMS) for the $45 long-term personal needs "
        "allowance. Resets to False in unspecified months."
    )
    reference = (
        "https://adminrules.utah.gov/public/rule/R414-304/Current%20Rules",
        "https://oepmanuals.dhhs.utah.gov/Medicaid/Table_II_A.htm",
    )

    def formula(person, period, parameters):
        return False
