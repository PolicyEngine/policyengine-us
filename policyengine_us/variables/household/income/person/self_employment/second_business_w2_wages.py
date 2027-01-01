from policyengine_us.model_api import *


class second_business_w2_wages(Variable):
    value_type = float
    entity = Person
    label = "W-2 wages paid by a second qualified business"
    unit = USD
    definition_period = YEAR
    default_value = 0
    uprating = "calibration.gov.irs.soi.employment_income_per_capita"
    documentation = (
        "Enter the second business's share of w2_wages_from_qualified_business. "
        "Keep the total in that entry. Use only for businesses outside the "
        "specified service category. Leave zero for one business or aggregation "
        "under Reg. 1.199A-4. For three or more businesses, the entered share "
        "and the remainder each represent a group sharing one limit."
    )
    reference = "https://uscode.house.gov/us/usc/t26/s199A/#b-2"
