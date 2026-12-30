from policyengine_us.model_api import *


class la_agi_exempt_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Louisiana income that is exempt from the adjusted gross income"
    defined_for = StateCode.LA
    unit = USD
    reference = (
        "https://dam.ldr.la.gov/taxforms/IT540i(2021)%20Instructions.pdf#page=9",
        "https://dam.ldr.la.gov/taxforms/IT-540-WEB-2021-F.pdf#page=8",
        "https://dam.ldr.la.gov/taxforms/IT540i%20WEB(2025)D11.pdf#page=7",  # Schedule E
        "https://www.legis.la.gov/legis/Law.aspx?d=101760",  # R.S. 47:293(9)(a)
    )
    definition_period = YEAR

    # Functions as subtractions.
    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.la.tax.income.exempt_income
        # Schedule E subtracts exempt income included in federal AGI.
        # Dependents' income is not in federal AGI; they report it on their
        # own return, so only the head's and spouse's amounts count.
        total_exempt_income = tax_unit_non_dep_add(tax_unit, period, p.sources)
        if p.reduction.in_effect:
            # Option 1 is to reduce the exempt income by a marginal rate
            reduced_exempt_income = p.reduction.rate.calc(total_exempt_income)
            # Option 2 multiplies the IT-540 line 9 federal tax deduction by
            # Schedule E line 4H (exempt income) divided by line 1 (federal AGI).
            agi = tax_unit("adjusted_gross_income", period)
            exempt_income_rate = np.zeros_like(agi)
            mask = agi != 0
            exempt_income_rate[mask] = total_exempt_income[mask] / agi[mask]
            federal_tax_deduction = tax_unit("la_federal_tax_deduction", period)
            reduced_federal_tax_deduction = federal_tax_deduction * exempt_income_rate
            smaller_adjustment = min_(
                reduced_federal_tax_deduction, reduced_exempt_income
            )
            # 2021 Schedule E line 4I uses the smaller option when line 9 is
            # positive and zero when no federal tax applies. Preserve prior years.
            federal_tax_deduction_eligible = federal_tax_deduction > 0
            final_exempt_income_reduction = where(
                federal_tax_deduction_eligible,
                smaller_adjustment,
                0 if period.start.year == 2021 else reduced_exempt_income,
            )
            return max_(total_exempt_income - final_exempt_income_reduction, 0)
        return total_exempt_income
