from policyengine_us.model_api import *


class co_withholding_allowance(Variable):
    value_type = float
    entity = Person
    label = "Colorado annual wage withholding allowance"
    documentation = (
        "Enter the annual DR 1098 allowance for the employee's W-4 election "
        "($5,500, $8,500 or $11,000 in 2027). It fits one job with steady pay "
        "all year. Leave blank or zero if unknown. "
        "The tax return filing status does not determine this election."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://tax.colorado.gov/sites/default/files/2026-11/DR_1098_2027.pdf#page=1"
    )
