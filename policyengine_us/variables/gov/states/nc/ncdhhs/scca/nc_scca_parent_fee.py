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
        parent_fee_rate = p.parent_fee_rate.value

        family_monthly_income = spm_unit("nc_scca_countable_income", period)

        parent_fee = family_monthly_income * parent_fee_rate

        person = spm_unit.members
        cps = person("nc_scca_cps_eligible", period)
        ordinary_child = person("nc_scca_child_eligible", period) & ~cps
        ordinary_child_need = ordinary_child & person(
            "nc_scca_child_need_eligible", period
        )
        family_need = spm_unit("nc_scca_caretaker_need_eligible", period) | spm_unit(
            "meets_ccdf_activity_test", period.this_year
        )
        ordinary_care = spm_unit.any(ordinary_child_need) | (
            spm_unit.any(ordinary_child) & family_need
        )
        waive_fee = spm_unit.any(cps) & ~ordinary_care
        return where(waive_fee, 0, np.round(parent_fee)).astype(int)
