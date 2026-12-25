from policyengine_us.model_api import *


class ny_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "New York TANF"
    unit = USD
    definition_period = MONTH
    defined_for = "ny_tanf_eligible"
    reference = (
        "https://www.nysenate.gov/legislation/laws/SOS/131-A",
        # Lines 41 and 59 round the deficit; the note on page 35 withholds
        # payments under $5 per half month. The form's amounts are in dollars
        # and cents.
        "https://www.nyc.gov/assets/hra/downloads/pdf/about/procedures/PD%2015-15-ELI.pdf#page=15",
        "https://www.nyc.gov/assets/hra/downloads/pdf/about/procedures/PD%2015-15-ELI.pdf#page=17",
        "https://www.nyc.gov/assets/hra/downloads/pdf/about/procedures/PD%2015-15-ELI.pdf#page=35",
    )

    def formula(spm_unit, period, parameters):
        need_standard = spm_unit("ny_tanf_need_standard", period)
        income = spm_unit("ny_tanf_countable_income", period)
        benefit = max_(need_standard - income, 0)
        return min_(benefit, need_standard)

    def formula_2015_06_01(spm_unit, period, parameters):
        need = spm_unit("ny_tanf_budgeted_need", period)
        income = spm_unit("ny_tanf_countable_income", period)
        # The budget runs in dollars and cents, so the deficit is taken to
        # the cent and then rounded down to a whole dollar (SSL 131-a(3)(c)).
        # Rounding to the cent also keeps float32 noise from moving an
        # exact-dollar deficit down a dollar.
        deficit = np.round(min_(max_(need - income, 0), need), 2)
        grant = np.floor(deficit)
        p = parameters(period).gov.states.ny.otda.tanf
        return where(grant >= p.minimum_payment, grant, 0)
