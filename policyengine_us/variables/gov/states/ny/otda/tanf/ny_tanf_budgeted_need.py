from policyengine_us.model_api import *


class ny_tanf_budgeted_need(Variable):
    value_type = float
    entity = SPMUnit
    label = "New York TANF need used in the needs test and grant"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        # Lines 38-41 for cases with recent assistance, lines 50-59 for others.
        "https://www.nyc.gov/assets/hra/downloads/pdf/about/procedures/PD%2015-15-ELI.pdf#page=14",
        "https://www.nyc.gov/assets/hra/downloads/pdf/about/procedures/PD%2015-15-ELI.pdf#page=16",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("ny_tanf_need_standard", period)

    def formula_2015_06_01(spm_unit, period, parameters):
        # The budget form rounds need down only for a new case or one closed for
        # more than four months. Rounding to cents first removes float32 noise.
        need = spm_unit("ny_tanf_need_standard", period)
        recent = spm_unit("ny_tanf_has_recent_assistance", period)
        return where(recent, need, np.floor(np.round(need, 2)))
