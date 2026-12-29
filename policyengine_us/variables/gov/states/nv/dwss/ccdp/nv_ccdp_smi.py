from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class nv_ccdp_smi(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nevada CCDP monthly 100% State Median Income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/ACF-118_CCDF_FFY_2025-2027_For_Nevada__3.pdf#page=36"

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        placed = spm_unit.members("nv_ccdp_protective_care_group", period) > 0
        size = size - spm_unit.sum(placed)
        state = spm_unit.household("state_code_str", period.this_year)
        return nv_ccdp_monthly_smi(size, state, period, parameters)


def nv_ccdp_monthly_smi(size, state, period, parameters):
    # Select the SMI table in effect for the program year starting October 1.
    year = period.start.year
    table_year = year if period.start.month >= 10 else year - 1
    annual_smi = smi(size, state, f"{table_year}-10-01", parameters)
    return annual_smi / MONTHS_IN_YEAR
