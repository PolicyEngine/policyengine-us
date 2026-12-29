from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.nd.dhs.ccap.eligibility.nd_ccap_diversion_waived_care_only import (
    qualifies_for_partial_waiver,
)


class nd_ccap_diversion_in_period(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.ND
    label = "North Dakota CCAP family receives Diversion or retains its waiver"
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40028/Content/Archive%20Documents/2023/ML%203768/400_28_45_45_25.htm",
        "https://www.nd.gov/dhs/policymanuals/40028/Content/400_28_25_05.htm",
        "https://www.nd.gov/dhs/policymanuals/40028/Content/400_28_45_05.htm",
        "https://www.nd.gov/dhs/policymanuals/40028/Content/ML/2026/CCAP%20Release%2026.3%20Effective%20October.1.2026.pdf#page=5",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("nd_ccap_tanf_diversion_enrolled", period)

    def formula_2020_10_01(spm_unit, period, parameters):
        active = spm_unit("nd_ccap_tanf_diversion_enrolled", period)
        # Trace uninterrupted enrollment back to the last Diversion month.
        # The service month's caretaker and child exceptions still apply.
        continuing = spm_unit("is_nd_ccap_enrolled", period) & ~active
        # A review is due every 18 months, including the service month.
        for _ in range(17):
            if not continuing.any() or period.start <= (2020, 10, 1):
                break
            continuing = continuing & ~spm_unit(
                "nd_ccap_new_eligibility_period", period
            )
            period = period.offset(-1)
            if not has_input_for_period(
                spm_unit.simulation, "is_nd_ccap_enrolled", period
            ):
                break
            continuing = continuing & spm_unit("is_nd_ccap_enrolled", period)
            received = spm_unit("nd_ccap_tanf_diversion_enrolled", period)
            if (continuing & received).any():
                waived = ~spm_unit("nd_ccap_tanf_copay_exception", period)
                if period.start >= (2026, 10, 1):
                    waived = waived | qualifies_for_partial_waiver(spm_unit, period)
                active = active | (continuing & received & waived)
            continuing = continuing & ~received
        return active
