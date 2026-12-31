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
        "Enter false if the family has no shelter obligation (code Y). "
        "For a part-year rent subsidy, enter all twelve months. Enter false "
        "for each subsidized month (code R) and true for each qualifying "
        "month. If all months match, annual housing assistance still "
        "disqualifies the unit for the year. DFS §905(B)(1)(c), code M, "
        "applies automatically to an unmarried, unemancipated minor parent "
        "living with their linked parent and dependent child. If the baby "
        "does not name the minor parent, a positive own_children_in_household "
        "can substitute only when the minor has exactly one other dependent "
        "in both the household and the SPM unit, younger than the minor "
        "and without parent IDs. Enter false "
        "for other qualifying code M arrangements, including residence "
        "with an adult relative or court-appointed guardian or custodian."
    )
    # Code S is automatic when the unit excludes an SSI recipient.
    #
    # Per ARW Chapter 1, Section 9.
