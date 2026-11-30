from policyengine_us.model_api import *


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

        # A.R.S. 43-1022(22) limits the subtraction to long-term gain included
        # in federal AGI. Federal Form 1040 line 7a nets short- and long-term
        # gains and losses on the filers' return.
        long_term_capital_gains = tax_unit_non_dep_add(
            tax_unit, period, ["long_term_capital_gains"]
        )
        federal_net_gain = tax_unit("filer_loss_limited_net_capital_gains", period)
        ltcg_in_agi = max_(0, min_(long_term_capital_gains, federal_net_gain))

        return ltcg_in_agi * p.rate
