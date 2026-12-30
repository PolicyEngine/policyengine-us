from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class nv_ccdp_smi(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nevada CCDP monthly 100% State Median Income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/ACF-118_CCDF_FFY_2025-2027_For_Nevada__3.pdf#page=36",
        # PDF pages 50-51
        "https://dwss.nv.gov/uploadedFiles/dwssnvgov/content/Care/Amended%20State%20Plan.pdf#page=50",
    )

    def formula(spm_unit, period, parameters):
        size = nv_ccdp_ordinary_size(spm_unit, period)
        state = spm_unit.household("state_code_str", period.this_year)
        return nv_ccdp_monthly_smi(size, state, period, parameters)


def nv_ccdp_ordinary_size(spm_unit, period):
    # From July 2024 foster and CPS placements have their own income groups.
    size = spm_unit("spm_unit_size", period.this_year)
    placed = spm_unit.members("nv_ccdp_protective_care_group", period) > 0
    return size - spm_unit.sum(placed)


def nv_ccdp_monthly_smi(size, state, period, parameters):
    # Nevada updates the income chart on October 1. The July 2022 chart
    # took up the fiscal year 2023 table early, as recorded by smi_year_lag.
    p = parameters(period).gov.states.nv.dwss.ccdp.income
    year = period.start.year
    program_year = year if period.start.month >= 10 else year - 1
    table_year = program_year - int(p.smi_year_lag)
    annual_smi = smi(size, state, f"{table_year}-10-01", parameters)
    # Placement groups call this helper directly. Match the precision Core
    # uses when it stores the ordinary household's monthly SMI.
    return np.asarray(annual_smi / MONTHS_IN_YEAR, dtype=np.float32)
