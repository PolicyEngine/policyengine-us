from policyengine_us.model_api import *


class dc_tanf_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC Temporary Assistance for Needy Families (TANF) countable resources"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.22#(b)(2)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-217.05#(a)(2)",
        "https://dhs.dc.gov/service/temporary-cash-assistance-needy-families-tanf",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/service_content/attachments/DC%20TANF%20State%20Plan_Oct-2023.pdf#page=40",
    )

    def formula(spm_unit, period, parameters):
        year = period.this_year
        assets = spm_unit("spm_unit_cash_assets", year)
        # Do not assign personal balances to an unitemized unit input.
        simulation = spm_unit.simulation
        if year in simulation.get_holder("spm_unit_cash_assets").get_input_periods(
            simulation.branch_name
        ):
            return assets
        person = spm_unit.members
        excluded = person("dc_tanf_receives_ssi", period) & ~person(
            "dc_tanf_is_deemed_parent", period
        )
        excluded &= ~person("dc_gac_eligible_child", period)
        personal_assets = add(
            person, year, ["bank_account_assets", "stock_assets", "bond_assets"]
        )
        assets = assets - spm_unit("dc_gac_countable_resources", period)
        return assets - spm_unit.sum(where(excluded, personal_assets, 0))
