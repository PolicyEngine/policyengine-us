from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.msp._asset_balance import (
    asset_balance,
)


class me_msp_qualifying_investment_assets(Variable):
    value_type = float
    entity = Person
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    defined_for = StateCode.ME
    label = "Maine MSP investments qualifying for the savings exclusion"
    documentation = """
    Portion of reported stocks, mutual funds and bonds held in accounts
    earning interest or dividends. The default includes bonds. Report the
    qualifying balance when other investments qualify or some bonds do not.
    """
    reference = (
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/ME/ME-19-0001_0.pdf#page=22",
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-332-SS-16-4",
    )

    def formula(person, period, parameters):
        return asset_balance(person, period, "bond_assets")
