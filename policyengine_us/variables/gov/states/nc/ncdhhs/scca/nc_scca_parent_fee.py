from policyengine_us.model_api import *


class nc_scca_parent_fee(Variable):
    value_type = int
    entity = SPMUnit
    label = "North Carolina Subsidized Child Care Assistance Program parent fee"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NC
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-8-CN26-03-Parent-Fees-2-BLACK.pdf#page=2"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.scca
        person = spm_unit.members
        cps = person("nc_scca_cps_eligible", period)
        fee_waived = person("nc_scca_child_fee_waived", period)
        covered = person("nc_scca_child_care_covered", period)
        continuing_income = person("nc_scca_cps_fee_income", period)
        verified_income = spm_unit.max(where(cps & ~fee_waived, continuing_income, -1))
        monthly_income = where(
            verified_income >= 0,
            verified_income,
            spm_unit("nc_scca_countable_income", period),
        )
        fee = np.round(max_(monthly_income, 0) * p.parent_fee_rate.value)
        # The waiver covers the referred child's care. A sibling's care bears the fee.
        waive_fee = spm_unit.any(fee_waived) & ~spm_unit.any(covered & ~fee_waived)
        return where(waive_fee, 0, fee).astype(int)
