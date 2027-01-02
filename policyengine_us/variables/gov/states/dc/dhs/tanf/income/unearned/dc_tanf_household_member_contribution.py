from policyengine_us.model_api import *


class dc_tanf_household_member_contribution(Variable):
    value_type = float
    entity = Person
    label = "Contribution of another adult at home to this person's support, counted by DC TANF"
    unit = USD
    definition_period = MONTH
    documentation = (
        "What an adult who lives here but isn't in the assistance unit, such as a "
        "partner who isn't the child's parent, or a brother, contributes to the "
        "support of the parent and the child. Enter it on the parent, or on the "
        "child if the parent gets SSI. Leave out everybody in the unit, because "
        "their own income counts, and leave out a stepparent, whose contribution "
        "isn't counted here. Enter money only. Food, clothing and shelter given "
        "in kind don't count. Blank means that nobody has reported a contribution. "
        "If the model includes a possible giver in the unit, only the contribution "
        "above that adult's countable income after the child support disregard "
        "and before child care costs counts. Income of an identified parent "
        "or of a spouse whom the model recognizes cannot offset the gift."
    )
    # An entry counts in its own month only.
    calculate_output = calculate_output_add
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.22",
        # Section 4.21, benefits in kind.
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=265",
    )
