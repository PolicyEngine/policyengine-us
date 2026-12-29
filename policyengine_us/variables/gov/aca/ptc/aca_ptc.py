from policyengine_us.model_api import *


class aca_ptc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Available ACA premium tax credit for tax unit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s36B/",
        "https://www.ecfr.gov/current/title-26/section-1.36B-3#p-1.36B-3(d)(1)(ii)",
    )
    documentation = (
        "This twelve-month credit is used for annual state premium assistance. "
        "Reported part-year family Medicaid reduces the credit at payment. "
        "The premium tax credit available to an eligible tax unit from 2014 "
        "onward. In the baseline, this is the benchmark premium less the "
        "required contribution, floored at zero (26 CFR 1.36B-3(d)(1)(ii)), "
        "before any cap at the selected plan's premium. A tax unit that files "
        "a return has this amount available regardless of Marketplace take-up. "
        "The model treats a tax unit that would otherwise not file as filing "
        "for the credit if it takes up coverage and has a positive credit "
        "before the filing condition. This uses effective_takes_up_aca, which "
        "follows takes_up_aca_if_eligible when no price response applies. Use "
        "used_aca_ptc for the credit the tax unit receives. "
        "For 2014 through 2017, benchmark premiums use 2018 rating-area "
        "premiums scaled by the national benchmark premium index."
    )
    defined_for = "is_aca_ptc_eligible"

    def formula(tax_unit, period, parameters):
        return 0

    def formula_2014(tax_unit, period, parameters):
        # IRC § 36B(a) conditions the PTC on filing a return (Form 8962), so
        # a tax unit that neither files nor takes up the credit receives $0.
        # Taking up the credit means filing to claim or reconcile it.
        credit = tax_unit("aca_ptc_before_filing_gate", period)
        files = tax_unit("files_return_for_aca_ptc", period)
        return credit * files
