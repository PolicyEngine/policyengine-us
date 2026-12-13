from policyengine_us.model_api import *


class mn_cdcc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota child and dependent care expense credit"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Starting in 2026, the phaseout reduces the calculated credit. "
        "Through 2025, the phaseout reduced a fixed cap determined by the number "
        "of qualifying individuals."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/2017/cite/290.067#stat.290.067.1",
        "https://www.revisor.mn.gov/laws/2017/1/1/",
        "https://www.revenue.state.mn.us/sites/default/files/2018-11/m1cd_18.pdf#page=3",
        "https://www.revenue.state.mn.us/sites/default/files/2019-12/m1cd_19.pdf#page=3",
        "https://www.revenue.state.mn.us/sites/default/files/2023-01/m1cd_20.pdf#page=3",
        "https://www.revenue.state.mn.us/sites/default/files/2023-02/m1cd_21.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2023-01/m1cd_22_0.pdf",
        "https://www.revisor.mn.gov/statutes/cite/290.067#stat.290.067.1",
    )
    defined_for = "mn_cdcc_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.credits.cdcc
        dep_count = tax_unit("mn_cdcc_dependent_count", period)
        # Minn. Stat. §290.067 computes the credit pursuant to IRC §21, whose
        # employment-related expenses cover childcare plus care for a
        # disabled adult qualifying individual (care_expenses).
        childcare = tax_unit("tax_unit_childcare_expenses", period)
        adult_care = add(tax_unit, period, ["care_expenses"])
        expenses = childcare + adult_care
        # ... cap expense by number of qualifying dependents
        eligible_count = min_(dep_count, p.maximum_dependents)
        maximum_eligible_expenses = min_(expenses, p.maximum_expense * eligible_count)
        # ... cap expense by lower earnings of head and spouse if present
        # Line 2
        capped_expenses = min_(
            maximum_eligible_expenses,
            tax_unit("min_head_spouse_earned", period),
        )
        # calculate pre-phaseout credit amount
        # Line 5
        agi = tax_unit("adjusted_gross_income", period)
        # Schedule M1CD Table 3 and Minn. Stat. §290.067, subd. 1b:
        # the percentage falls only when AGI exceeds a cutoff.
        pre_phaseout_amount = capped_expenses * p.expense_fraction.calc(agi, right=True)

        if p.phaseout_reduces_credit:
            # Minn. Stat. §290.067, subd. 1(a), effective in 2026.
            reduction = max_(0, agi - p.phaseout_threshold) * p.phaseout_rate
            return max_(0, pre_phaseout_amount - reduction)

        # Through 2025, excess AGI reduces the fixed cap on the credit.
        phaseout_amount = tax_unit("mn_cdcc_phase_out", period)
        smaller_of_expenses_and_reduced_credit = min_(
            pre_phaseout_amount, phaseout_amount
        )
        return where(
            agi > p.phaseout_threshold,
            smaller_of_expenses_and_reduced_credit,
            pre_phaseout_amount,
        )
