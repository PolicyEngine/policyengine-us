from policyengine_us.model_api import *


def dc_cash_assets(person, period, *, gac=False):
    """Each person's own savings, with every account to the cent."""
    # This list must mirror spm_unit_cash_assets.adds, which TANF reads when a
    # total is entered for the whole SPM unit.
    accounts = ["bank_account_assets", "stock_assets", "bond_assets"]
    if gac:
        accounts.append("dc_gac_other_countable_resources")
    # Add in float64, because float32 loses the cents of large amounts.
    balances = [
        np.round(person(account, period.this_year).astype(np.float64), 2)
        for account in accounts
    ]
    if gac:
        # An overdraft cannot offset another available resource.
        balances = np.maximum(balances, 0)
    return np.add.reduce(balances)


class dc_gac_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC General Assistance for Children (GAC) countable resources"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    documentation = (
        "Available savings and other countable property of eligible children. The "
        "caretaker's savings don't count. A total entered for the whole "
        "SPM unit doesn't say who owns it, so none of it counts here."
    )
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(c)(1)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-217.05#(a)(2)",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        savings = dc_cash_assets(person, period, gac=True)
        return spm_unit.sum(savings * person("dc_gac_eligible_child", period))
