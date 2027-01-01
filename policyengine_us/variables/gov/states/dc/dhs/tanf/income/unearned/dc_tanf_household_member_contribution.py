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
        "child if the parent gets SSI. Leave out a stepparent and everybody in the "
        "unit: their own income counts. Enter money only: food, clothing and "
        "shelter given in kind don't count. Blank means that nobody has reported a "
        "contribution. The model can keep adults in the unit whom neither a count "
        "of own children nor the parent ID of a claimed child shows as parents. The "
        "contribution then counts only as far as it is more than the income of those "
        "adults which counts already, before child care costs."
    )
    # An entry counts in its own month only.
    calculate_output = calculate_output_add
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.22",
        # Section 4.21, benefits in kind.
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=265",
    )
