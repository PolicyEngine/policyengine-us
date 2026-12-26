from policyengine_us.model_api import *


class co_collegeinvest_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado collegeinvest subtraction"
    unit = USD
    documentation = (
        "The tax unit reports a total contribution and a beneficiary count, "
        "which defaults to one. The model applies a combined limit. Enter "
        "co_collegeinvest_contributions_over_limit when payments for any "
        "beneficiary exceed the individual limit. "
        "The joint limit applies to the couple together. A beneficiary funded "
        "by both spouses counts once, so enter that beneficiary in "
        "count_529_contribution_beneficiaries for one spouse only. A "
        "dependent's count and payments are left out. An entered tax unit "
        "total replaces individual payments."
    )
    definition_period = YEAR
    reference = (
        "https://tax.colorado.gov/sites/tax/files/documents/DR0104AD_2022.pdf#page=1",
        "https://tax.colorado.gov/sites/tax/files/documents/DR_104_Book_2022.pdf#page=12",
        # C.R.S. 39-22-104(4)(i)(II)(B)-(C), PDF pages 392-393.
        "https://content.leg.colorado.gov/sites/default/files/images/olls/crs2024-title-39.pdf#page=392",
    )
    defined_for = StateCode.CO

    def formula(tax_unit, period, parameters):
        if has_input_for_period(tax_unit.simulation, "investment_in_529_plan", period):
            investment_amount = max_(tax_unit("investment_in_529_plan", period), 0)
        else:
            person = tax_unit.members
            payments = person("investment_in_529_plan_indv", period).astype(float)
            filers = ~person("is_tax_unit_dependent", period)
            investment_amount = tax_unit.sum(max_(payments.round(2), 0) * filers)
        p = parameters(
            period
        ).gov.states.co.tax.income.subtractions.collegeinvest_contribution
        beneficiaries = tax_unit_non_dep_add(
            tax_unit, period, ["count_529_contribution_beneficiaries"]
        )
        cap = p.max_amount[tax_unit("filing_status", period)] * max_(beneficiaries, 1)
        excess = tax_unit("co_collegeinvest_contributions_over_limit", period)
        # Before the cap took effect, no payment could exceed it.
        excess = where(np.isfinite(cap), max_(excess, 0), 0)
        return min_(max_(investment_amount - excess, 0), cap)
