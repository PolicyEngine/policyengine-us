from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class ct_c4k_smi(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.CT
    label = "Annual Connecticut Care 4 Kids state median income for the month"
    reference = "https://www.ctoec.org/forms-documents/c4k-annual-state-median-incomes-transmittal-fy-2025.pdf#page=2"

    def formula(spm_unit, period, parameters):
        return spm_unit("hhs_smi", period.this_year)

    def formula_2024_10_01(spm_unit, period, parameters):
        year = period.start.year
        program_year_start = year if period.start.month >= 10 else year - 1
        size = spm_unit("spm_unit_size", period.this_year)
        return smi(size, "CT", f"{program_year_start}-10-01", parameters)
