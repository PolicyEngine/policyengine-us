from policyengine_us.model_api import *


class ny_tanf_budgeted_need(Variable):
    value_type = float
    entity = SPMUnit
    label = "New York TANF need used in the needs test and grant"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        # SSL 131-a(2)(e): need "shall be rounded to the next lower whole
        # dollar amount".
        "https://www.nysenate.gov/legislation/laws/SOS/131-A",
        # Lines 38-41 for cases with recent assistance, lines 50-59 for others.
        "https://www.nyc.gov/assets/hra/downloads/pdf/about/procedures/PD%2015-15-ELI.pdf#page=14",
        "https://www.nyc.gov/assets/hra/downloads/pdf/about/procedures/PD%2015-15-ELI.pdf#page=16",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("ny_tanf_need_standard", period)

    def formula_2015_06_01(spm_unit, period, parameters):
        # The statute rounds need down to a whole dollar for every case. The
        # 2015 budget form keeps cents for a case with recent assistance; the
        # statute governs. Need is taken to the cent first, as the budget
        # runs in dollars and cents, which also keeps float32 noise from
        # moving a whole-dollar need down a dollar.
        need = spm_unit("ny_tanf_need_standard", period)
        return np.floor(np.round(need, 2))
