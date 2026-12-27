from policyengine_us.model_api import *


class dc_tanf_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC Temporary Assistance for Needy Families (TANF) countable resources"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-217.05#(a)(2)",
        "https://dhs.dc.gov/service/temporary-cash-assistance-needy-families-tanf",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/service_content/attachments/DC%20TANF%20State%20Plan_Oct-2023.pdf#page=40",
    )

    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        # Only the TANF unit's members count, so leave out the savings of
        # children who get only General Assistance for Children.
        total = spm_unit("spm_unit_cash_assets", period.this_year)
        return total - spm_unit("dc_gac_countable_resources", period)
