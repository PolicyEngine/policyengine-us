from policyengine_us.model_api import *


class dc_gac_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC General Assistance for Children (GAC) countable resources"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    documentation = (
        "The savings that the eligible children own themselves. The "
        "caretaker's savings don't count. A total entered for the whole "
        "SPM unit doesn't say who owns it, so none of it counts here."
    )
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(c)(1)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-217.05#(a)(2)",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        # This list must mirror spm_unit_cash_assets.adds, because TANF counts
        # the rest of that total.
        assets = add(
            spm_unit.members,
            period.this_year,
            ["bank_account_assets", "stock_assets", "bond_assets"],
        )
        return spm_unit.sum(assets * spm_unit.members("dc_gac_eligible_child", period))
