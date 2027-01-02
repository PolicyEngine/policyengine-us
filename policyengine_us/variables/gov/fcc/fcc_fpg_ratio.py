from policyengine_us.model_api import *


class fcc_fpg_ratio(Variable):
    value_type = float
    entity = SPMUnit
    label = "Federal poverty ratio per FCC"
    documentation = "SPM unit's gross income, all members included, over its federal poverty guideline."
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-47/section-54.400#p-54.400(f)",
        "https://www.ecfr.gov/current/title-47/section-54.1800#p-54.1800(m)",
    )
    unit = "/1"

    def formula(spm_unit, period, parameters):
        income = np.round(add(spm_unit, period, ["fcc_gross_income_person"]), 2)
        return income / spm_unit("spm_unit_fpg", period)

    def formula_2012(spm_unit, period, parameters):
        # Round each member's stored float32 amount before adding. Below $131,072
        # that gives back the exact cents. Above it an amount can be a cent off.
        amounts = spm_unit.members("fcc_gross_income_person", period)
        income = spm_unit.sum(np.round(np.float64(amounts), 2))
        fpg = spm_unit("spm_unit_fpg", period)
        return income / fpg
