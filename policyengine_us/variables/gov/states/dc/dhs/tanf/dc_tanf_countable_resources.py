from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.gac.dc_gac_countable_resources import (
    dc_cash_assets,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    dc_tanf_identified_parent,
    dc_tanf_receives_ssi,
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
        # § 4-205.11(b) controls over the manual's exclusion of SSI parents.
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.11#(b)",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=242",
        "https://dhs.dc.gov/service/temporary-cash-assistance-needy-families-tanf",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/service_content/attachments/DC%20TANF%20State%20Plan_Oct-2023.pdf#page=40",
    )

    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("dc_tanf_is_assistance_unit_member", period)
        counted = member | (
            dc_tanf_identified_parent(person, period)
            & dc_tanf_receives_ssi(person, period)
        )
        savings = dc_cash_assets(person, period)
        unit_savings = spm_unit.sum(savings * counted)
        year = period.this_year
        if has_input_for_period(spm_unit.simulation, "spm_unit_cash_assets", year):
            # A total entered for the SPM unit replaces the members' savings,
            # less the accounts that the other people list as their own.
            # Core gives units without an entry a zero, so zero is a blank.
            entered = spm_unit("spm_unit_cash_assets", year).astype(np.float64)
            rest = np.round(entered, 2) - spm_unit.sum(savings * ~counted)
            unit_savings = where(entered == 0, unit_savings, rest)
        return np.round(unit_savings, 2)
