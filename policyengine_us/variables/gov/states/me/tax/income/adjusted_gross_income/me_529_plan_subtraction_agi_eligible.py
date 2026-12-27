from policyengine_us.model_api import *


class me_529_plan_subtraction_agi_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Federal AGI does not exceed the limit for Maine's 529 plan subtraction"
    definition_period = YEAR
    reference = (
        "https://legislature.maine.gov/statutes/36/title36sec5122.html",  # 2(YY)
        "https://legislature.maine.gov/legis/bills/bills_122nd/chapters/PUBLIC519-176.asp",
    )
    defined_for = StateCode.ME

    def formula_2015(tax_unit, period, parameters):
        p = parameters(period).gov.states.me.tax.income.agi.subtractions.plan_529
        limit = p.agi_limit[tax_unit("filing_status", period)]
        agi = tax_unit("adjusted_gross_income", period).astype(np.float64)

        # A stored amount near $200,000 is up to 0.8 cents off, so a couple one
        # cent over the limit can read as exactly at it. Work out the same AGI
        # from each person's yearly amounts, each rounded to the cent.
        person = tax_unit.members

        def cents(name):
            return np.round(add(person, period, [name]).astype(np.float64), 2)

        wages = cents("employment_income")
        gross_income = -cents("excluded_medicaid_waiver_payments")
        largest = wages
        for source in parameters(period).gov.irs.gross_income.sources:
            if source == "irs_employment_income":
                amount = max_(0, wages - cents("pre_tax_contributions"))
            else:
                amount = max_(0, cents(source))
            gross_income = gross_income + amount
            largest = max_(largest, amount)
        filer = ~person("is_tax_unit_dependent", period)
        deductions = tax_unit("above_the_line_deductions", period).astype(np.float64)
        agi_to_the_cent = np.round(
            tax_unit.sum(filer * gross_income) - np.round(deductions, 2), 2
        )
        # Large stored amounts are more than a cent apart, so their cents are
        # lost. If the two AGIs differ by more, the household entered its AGI.
        cents_known = np.spacing(tax_unit.max(largest).astype(np.float32)) < 0.01
        same_agi = np.abs(agi_to_the_cent - agi) < 0.05
        return where(cents_known & same_agi, agi_to_the_cent, agi) <= limit
