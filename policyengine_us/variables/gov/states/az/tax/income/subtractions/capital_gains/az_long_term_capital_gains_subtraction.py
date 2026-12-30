from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
)


class az_long_term_capital_gains_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arizona long-term capital gains subtraction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = (
        "https://www.azleg.gov/ars/43/01022.htm",
        # PDF pages 13, 32
        "https://azdor.gov/sites/default/files/document/FORMS_INDIVIDUAL_2025_140i.pdf#page=13",
        "https://azdor.gov/sites/default/files/2023-03/FORMS_INDIVIDUAL_2022_140i.pdf#page=31",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.az.tax.income.subtractions.capital_gains

        # A.R.S. 43-1022(22) subtracts part of the net long-term capital gain
        # included in federal AGI. The Form 140 worksheet takes the long-term
        # gain alone: "Do not include any short-term capital gains or (losses)
        # in this worksheet". A tax unit dependent's gains are on the
        # dependent's own return. With an overall loss on the filers' return,
        # no gain is in federal AGI.
        # Capital gain distributions reported without Schedule D stay out.
        # The inputs do not record when the fund acquired its assets.
        long_term_capital_gains = tax_unit_non_dep_add(
            tax_unit, period, ["long_term_capital_gains"]
        )
        # A.R.S. 43-1022(22) requires acquisition after December 31, 2011.
        # The 2025 Form 140 instructions (p. 32) treat unknown dates as older,
        # and their worksheet nets the gains and losses of the whole return.
        older = tax_unit_non_dep_add(
            tax_unit,
            period,
            ["long_term_capital_gains_on_assets_acquired_before_2012"],
        )
        # A net loss on older assets doesn't raise the subtraction.
        long_term_capital_gains = long_term_capital_gains - max_(0, older)
        federal_net_gain = filer_schedule_d_lines(tax_unit, period).line_16
        ltcg_in_agi = where(federal_net_gain > 0, max_(0, long_term_capital_gains), 0)

        return ltcg_in_agi * p.rate
