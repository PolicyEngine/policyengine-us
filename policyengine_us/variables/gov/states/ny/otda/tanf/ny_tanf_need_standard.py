from policyengine_us.model_api import *


class ny_tanf_need_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "New York TANF need standard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = "https://www.nysenate.gov/legislation/laws/SOS/131-A"

    def formula(spm_unit, period, parameters):
        # Standard of need = basic monthly allowance
        # + home energy allowance + supplemental home energy allowance
        # + shelter allowance (capped at the local agency maximum).
        return add(
            spm_unit,
            period,
            [
                "ny_tanf_basic_monthly_allowance",
                "ny_tanf_home_energy_allowance",
                "ny_tanf_supplemental_home_energy_allowance",
                "ny_tanf_shelter_allowance",
            ],
        )

    def formula_2012_10_01(spm_unit, period, parameters):
        # Social Services Law § 131-a(2)(e) rounds monthly need down to whole dollars.
        need = ny_tanf_need_standard.formula(spm_unit, period, parameters)
        return np.floor(need.astype(np.float32))
