from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_before_filing_gate_by_month import (
    uses_coverage_month_credit,
)
from policyengine_us.variables.gov.aca.ptc.aca_ptc_coverage_family_premium_by_month import (
    marketplace_prices,
    priced_month_share,
)


class marketplace_gross_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Marketplace premium before tax credits"
    unit = USD
    definition_period = YEAR
    documentation = (
        "The whole policy price. California from 2027 uses the monthly prices "
        "behind the credit, before allocating shared policies. An entered plan "
        "price counts even without enrollment. An entered family premium prices "
        "the whole policy only when every enrollee belongs to that family."
    )

    def formula(tax_unit, period, parameters):
        return max_(0, tax_unit("selected_marketplace_plan_premium_proxy", period))

    def formula_2027(tax_unit, period, parameters):
        california = uses_coverage_month_credit(tax_unit, period)
        if not california.all():
            annual = max_(
                0, tax_unit("selected_marketplace_plan_premium_proxy", period)
            )
            if not california.any():
                return annual

        plan, family, shared, quoted, months_outside = marketplace_prices(
            tax_unit, period, parameters, period.get_subperiods(MONTH)
        )
        enrolled = tax_unit("enrolls_in_aca_marketplace", period)
        prices = where(enrolled, where(shared, plan, family), where(quoted, plan, 0))
        gross = prices.sum(axis=0) * priced_month_share(prices, months_outside)
        if california.all():
            return gross
        return where(california, gross, annual)
