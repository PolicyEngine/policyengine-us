from policyengine_core.periods import instant
from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class nc_scca_smi(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "North Carolina SCCA monthly state median income"
    defined_for = StateCode.NC
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/2024-SMI-FPL-Chart-Attachment.pdf#page=1",
        "https://policies.ncdhhs.gov/wp-content/uploads/2025-SMI-FPL-Chart-Attachment.pdf#page=1",
        "https://policies.ncdhhs.gov/wp-content/uploads/DCDL-2026-10-SMI-FPL-Chart-DCDL-Attachment.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.scca.income
        size = spm_unit("spm_unit_size", period.this_year)
        table_date = instant(period).offset(-int(p.smi_year_lag), "year")
        return smi(size, "NC", table_date, parameters) / MONTHS_IN_YEAR
