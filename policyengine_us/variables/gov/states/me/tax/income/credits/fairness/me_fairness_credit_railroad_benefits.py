from policyengine_us.model_api import *


class me_fairness_credit_railroad_benefits(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    label = "Maine fairness credit railroad benefits of the head and spouse outside federal AGI"
    documentation = (
        "Railroad retirement benefits the head and spouse receive, to the "
        "extent federal adjusted gross income leaves them out: the tier 1 "
        "benefits and the tax-free part of the rest of the annuity. The "
        "credits use the claimant's individual income, or a married couple's "
        "joint income, so a tax unit dependent's benefits are the dependent's "
        "own."
    )
    definition_period = YEAR
    reference = (
        "https://legislature.maine.gov/statutes/36/title36sec5213-A.html",  # 1. B. (3)
        "https://legislature.maine.gov/statutes/36/title36sec5219-KK.html",  # 1. D. (3)
        # PDF pages 1, 4: .01(B) and (C), "individual income" and "joint
        # income", and .03, "the taxpayer's federal adjusted gross income".
        "https://www.maine.gov/revenue/sites/maine.gov.revenue/files/inline-files/Rule_813_May_2023.pdf#page=1",
    )
    defined_for = StateCode.ME

    def formula(tax_unit, period, parameters):
        # The tier 1 variable already holds only the head's and spouse's
        # benefits; the tax-free annuity is a person input summed here over
        # the head and spouse.
        return tax_unit_non_dep_add(
            tax_unit,
            period,
            [
                "tax_exempt_railroad_social_security_equivalent_benefits",
                "tax_exempt_railroad_pension_benefits",
            ],
        )
