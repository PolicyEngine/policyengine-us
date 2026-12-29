from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.ms.dhs.ccpp.ms_ccpp_countable_military_retirement_income import (
    family_size,
)


class ms_ccpp_smi(Variable):
    value_type = float
    entity = SPMUnit
    label = "Mississippi CCPP monthly state median income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.mdhs.ms.gov/wp-content/uploads/2026/10/2027-Copayment-Chart.pdf#page=3",
        # PDF pages 2-3
        "https://acf.gov/sites/default/files/documents/ocs/COMM_LIHEAP_Att4SMITable_States_FY2027.pdf#page=2",
    )

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep the annual SMI precise when it is stored as a monthly value.
        self.dtype = np.dtype(np.float64)

    def formula(spm_unit, period, parameters):
        original = spm_unit("hhs_smi", period)
        size = family_size(spm_unit, period)
        state = spm_unit.household("state_code_str", period.this_year)
        unit_size = spm_unit("spm_unit_size", period.this_year)
        adjusted = adjusted_smi(
            spm_unit, period, parameters, size, state, period.this_year
        )
        return where(size == unit_size, original, adjusted)

    def formula_2026_10_01(spm_unit, period, parameters):
        # The federal fiscal year starts on October 1.
        start = period.start
        fiscal_year_start = f"{start.year - (start.month < 10)}-10-01"
        size = family_size(spm_unit, period)
        state = spm_unit.household("state_code_str", period.this_year)
        return adjusted_smi(
            spm_unit, period, parameters, size, state, fiscal_year_start
        )


def adjusted_smi(spm_unit, period, parameters, size, state, table_period):
    # Carry the annual reform's proportional change into the fiscal-year table.
    unit_size = spm_unit("spm_unit_size", period.this_year)
    unit = smi(unit_size, state, period.this_year, parameters)
    original = spm_unit("hhs_smi", period.this_year)
    factor = where(
        original == unit.astype(original.dtype),
        1,
        original.astype(np.float64) / max_(unit, 1),
    )
    return smi(size, state, table_period, parameters) * factor / MONTHS_IN_YEAR
