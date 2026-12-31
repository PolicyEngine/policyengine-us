from policyengine_us.model_api import *


class me_529_plan_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Maine subtraction for contributions to 529 plans"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://legislature.maine.gov/statutes/36/title36sec5122.html",  # 2(YY)
        "https://legislature.maine.gov/legis/bills/getPDF.asp?paper=SP0031&item=5&snum=130",
        "https://www.nextgenforme.com/maine-state-tax-deduction/",
        # Tax years 2007 to 2015: enacted by section LLL-3, repealed by DD-12.
        "https://legislature.maine.gov/legis/bills/bills_122nd/chapters/PUBLIC519-176.asp",
        "https://lldc.mainelegislature.org/Open/Laws/2015/2015_PL_c267.pdf#page=320",
    )
    defined_for = StateCode.ME

    # Earlier federal income parameters are incomplete. Keep the prior zero
    # before 2015 rather than evaluating an unsupported AGI calculation.
    def formula_2015(tax_unit, period, parameters):
        p = parameters(period).gov.states.me.tax.income.agi.subtractions.plan_529
        # The law caps each beneficiary's contributions, not their total.
        total = np.round(
            tax_unit("investment_in_529_plan", period).astype(np.float64), 2
        )
        excess = tax_unit("me_529_plan_contributions_above_cap", period).astype(
            np.float64
        )
        contributions = max_(total - max_(np.round(excess, 2), 0), 0)
        beneficiaries = add(
            tax_unit,
            period,
            ["count_529_contribution_beneficiaries"],
        )
        if period.start.year == 2015:
            # Without a split, keep the prior zero if any one beneficiary
            # could exceed the cap. An explicit zero settles the question.
            unknown = (beneficiaries > 1) & (total > p.cap) & (excess < 0)
            contributions = where(unknown, 0, contributions)
        cap = p.cap * beneficiaries
        eligible = tax_unit("me_529_plan_subtraction_agi_eligible", period)
        return eligible * min_(contributions, cap)
