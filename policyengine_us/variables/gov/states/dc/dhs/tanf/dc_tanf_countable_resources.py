from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.gac.dc_gac_countable_resources import (
    dc_cash_assets,
)


class dc_tanf_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC Temporary Assistance for Needy Families (TANF) countable resources"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-217.05#(a)(2)",
        # An SSI recipient's assets are never considered for the others.
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=242",
        "https://dhs.dc.gov/service/temporary-cash-assistance-needy-families-tanf",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/service_content/attachments/DC%20TANF%20State%20Plan_Oct-2023.pdf#page=40",
    )

    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        # Only the TANF unit's members count, so leave out the savings of people
        # who get SSI and of children who get only General Assistance for
        # Children.
        person = spm_unit.members
        member = person("dc_tanf_is_assistance_unit_member", period)
        savings = dc_cash_assets(person, period)
        unit_savings = spm_unit.sum(savings * member)
        year = period.this_year
        if has_input_for_period(spm_unit.simulation, "spm_unit_cash_assets", year):
            # A total entered for the SPM unit replaces the members' savings,
            # less the accounts that the other people list as their own.
            # Core gives units without an entry a zero, so zero is a blank.
            entered = spm_unit("spm_unit_cash_assets", year).astype(np.float64)
            rest = np.round(entered, 2) - spm_unit.sum(savings * ~member)
            unit_savings = where(entered == 0, unit_savings, rest)
        return unit_savings
