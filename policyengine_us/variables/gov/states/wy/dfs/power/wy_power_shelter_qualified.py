from policyengine_us.model_api import *


class wy_power_shelter_qualified(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wyoming POWER shelter qualified"
    definition_period = MONTH
    reference = (
        "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/",
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-900-extended-menu/",
    )
    defined_for = StateCode.WY
    default_value = True
    documentation = (
        "For a part-year rent subsidy, enter all twelve months. Enter false "
        "for each subsidized month (code R) and true for each qualifying "
        "month. If all months match, annual housing assistance still "
        "disqualifies the unit for the year."
    )
    # Set this flag to False for Y, M or S:
    # - Code Y: No obligation to pay shelter costs (completely furnished)
    # - Code M: Minor parent with dependent children living with parent(s),
    #           adult relative, or court-appointed guardian/custodian
    # - Code S: Unit excludes an individual due to receiving SSI
    #
    # Per ARW Chapter 1, Section 9.
