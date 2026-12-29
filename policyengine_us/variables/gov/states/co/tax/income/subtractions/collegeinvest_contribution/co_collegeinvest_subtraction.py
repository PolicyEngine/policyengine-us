from policyengine_us.model_api import *


def _reported_totals(tax_unit, period):
    simulation = tax_unit.simulation
    name = "investment_in_529_plan"
    if not has_input_for_period(simulation, name, period):
        return False
    # Core fills omitted rows with zero. Preserve an explicit zero override.
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("tax_units")
    if not rows:
        return True  # Direct array inputs supply every row.
    entered = []
    for row in rows.values():
        value = row.get(name)
        if isinstance(value, dict):
            value = value.get(str(period), value.get(period.start.year))
        entered.append(value is not None)
    if not any(entered):
        return True  # Totals set after the situation was built supply every row.
    return np.tile(entered, tax_unit.count // len(rows))


class co_collegeinvest_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado collegeinvest subtraction"
    unit = USD
    documentation = (
        "The tax unit reports a total contribution and a beneficiary count, "
        "which defaults to one. The model applies a combined limit. Enter "
        "co_collegeinvest_contributions_over_limit when payments for any "
        "beneficiary exceed the individual limit. Leaving excess blank "
        "assumes zero and may overstate the subtraction for uneven payments. "
        "The joint limit applies to the couple together. A beneficiary funded "
        "by both spouses counts once, so enter that beneficiary in "
        "count_529_contribution_beneficiaries for one spouse only. A "
        "dependent's count and payments are left out. An entered tax unit "
        "total replaces individual payments for that return only and must "
        "exclude dependent payments."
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
        reported = _reported_totals(tax_unit, period)
        investment_amount = max_(tax_unit("investment_in_529_plan", period), 0)
        if not np.all(reported):
            person = tax_unit.members
            payments = person("investment_in_529_plan_indv", period).astype(float)
            filers = ~person("is_tax_unit_dependent", period)
            individual = tax_unit.sum(max_(payments.round(2), 0) * filers)
            investment_amount = where(reported, investment_amount, individual)
        p = parameters(
            period
        ).gov.states.co.tax.income.subtractions.collegeinvest_contribution
        filing_status = tax_unit("filing_status", period)
        # One person files a return that isn't joint. Without entered roles, the
        # model can take an unmarried partner for a spouse. That partner's
        # beneficiaries don't add a limit.
        members = tax_unit.members
        counts = members("count_529_contribution_beneficiaries", period) * ~members(
            "is_tax_unit_dependent", period
        )
        beneficiaries = where(
            filing_status == filing_status.possible_values.JOINT,
            tax_unit.sum(counts),
            tax_unit.max(counts),
        )
        cap = p.max_amount[filing_status] * max_(beneficiaries, 1)
        excess = tax_unit("co_collegeinvest_contributions_over_limit", period)
        # Before the cap took effect, no payment could exceed it.
        excess = where(np.isfinite(cap), max_(excess, 0), 0)
        return min_(max_(investment_amount - excess, 0), cap)
