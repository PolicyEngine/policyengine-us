from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.ee.aeo.liheap.payment.ar_liheap_matrix_amount import (
    ar_liheap_heating_matrix,
)


class ar_liheap(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Arkansas LIHEAP regular heating benefit"
    defined_for = "ar_liheap_eligible"
    documentation = (
        "Annual regular heating grant from the FY2025 through FY2027 fuel matrices. "
        "Other years use parameter backfilling and are unverified estimates."
    )
    reference = (
        # Sections 4.8.1, 6.1 and figure 17.
        # PDF pages 54, 73, 87
        "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=54",
        "https://liheapch.acf.gov/docs/2027/state-plans/AR_Plan_2027.pdf#page=11",
        "https://liheapch.acf.gov/docs/2026/state-plans/AR_Plan_2026.pdf#page=11",
    )

    def formula(spm_unit, period, parameters):
        # Regular assistance is a fixed grant, not capped by the reported bill.
        # Unsupported fuel mappings are documented in the matrix variable.
        # The ungated matrix quotes the requested schedule. A grant can
        # actually use it only for a separately billed secondary fuel.
        amount = spm_unit("ar_liheap_matrix_amount", period)
        secondary = spm_unit("ar_liheap_requested_secondary_heating_type", period)
        billed = spm_unit("ar_liheap_has_secondary_heating_bill", period)
        unbilled = (secondary != secondary.possible_values.NONE) & ~billed
        if not np.any(unbilled):
            return amount
        primary = ar_liheap_heating_matrix(spm_unit, period, parameters, False)
        return where(unbilled, primary, amount)
