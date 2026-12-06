from policyengine_us.model_api import *


class wi_childcare_expense_dependent_care_benefits(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin dependent care benefits for the childcare expense credit"
    documentation = (
        "Excluded and deducted employer dependent care benefits that reduce "
        "qualified expenses for the Wisconsin additional child and dependent "
        "care credit (Schedule WI-2441, line 4)."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.wi.gov/TaxForms2024/2024-ScheduleWI-2441f.pdf#page=1",
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleWI-2441f.pdf#page=1",
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleWI-2441-Inst.pdf#page=3",
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/01/6/n/1",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.wi.tax.income.credits.childcare_expense
        # Line 4 enters the sum of federal Form 2441 lines 24 and 25, but no
        # more than Wisconsin's cap: Wisconsin did not adopt the P.L. 119-21
        # increase of the IRC 129 cap to $7,500 ($3,750) for 2026. Like Form
        # 2441 line 21, a separate filer treated as unmarried under IRC
        # 21(e)(4) takes the unmarried cap.
        filing_status = tax_unit("filing_status", period)
        treated_as_unmarried = tax_unit("cdcc_treated_as_unmarried", period)
        cap = where(
            treated_as_unmarried,
            p.dependent_care_benefit_cap["SINGLE"],
            p.dependent_care_benefit_cap[filing_status],
        )
        federal = tax_unit("dependent_care_assistance_exclusion", period)
        return min_(federal, cap)
