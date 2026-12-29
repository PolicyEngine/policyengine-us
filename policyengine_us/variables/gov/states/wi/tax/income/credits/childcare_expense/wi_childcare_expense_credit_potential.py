from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.credits.cdcc.cdcc_limit import (
    credit_exclusion,
)


class wi_childcare_expense_credit_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin childcare expense credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.wi.gov/TaxForms2022/2022-Form1f.pdf#page=2",
        "https://www.revenue.wi.gov/TaxForms2022/2022-Form1-Inst.pdf#page=17",
        "https://docs.legis.wisconsin.gov/misc/lfb/informational_papers/january_2023/0002_individual_income_tax_informational_paper_2.pdf",
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/07/9g",
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleWI-2441f.pdf#page=1",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.wi.tax.income
        p_wi = p.credits.childcare_expense

        wi_max_expense = p_wi.max_expense

        if wi_max_expense > 0:
            # For 2024+, Wisconsin Act 101 of 2023 sets its own expense cap of
            # $10,000 per qualifying individual (§71.07(9g)(c)5), replacing the
            # federal per-individual limit under IRC §21(c).
            count_eligible = tax_unit("capped_count_cdcc_eligible", period)
            wi_expense_limit = wi_max_expense * count_eligible
            # §71.07(9g)(b)2. swaps only the §21(c) dollar cap for the (c)5.
            # limits, so the §21 employment-related expense definition
            # applies: childcare plus care for a disabled adult qualifying
            # individual (care_expenses).
            # Only childcare for a qualifying individual counts (IRC
            # 21(b)(2)(A)(ii)): outside the claimant filing exception, a
            # return whose filer can be claimed has no qualifying child
            # under 13 (152(b)(1)), unless incapable of self-care.
            childcare = tax_unit("cdcc_qualifying_childcare_expenses", period)
            adult_care = add(tax_unit, period, ["care_expenses"])
            raw_expenses = childcare + adult_care
            # Schedule WI-2441 line 2 includes expenses paid with excluded
            # dependent care benefits; line 5 then subtracts the line 4
            # benefits from the line 3 expenses before the line 6 cap.
            # Wisconsin keeps its own section 129 cap even after 2025.
            cap = where(
                tax_unit("cdcc_treated_as_unmarried", period),
                p.dependent_care_exclusion_cap["SINGLE"],
                p.dependent_care_exclusion_cap[tax_unit("filing_status", period)],
            )
            benefits = min_(credit_exclusion(tax_unit, period, parameters), cap)
            net_expenses = max_(raw_expenses - benefits, 0)
            # Cap to WI limit, then also cap to min head/spouse earned (§21(d))
            wi_capped_expenses = min_(net_expenses, wi_expense_limit)
            wi_relevant_expenses = min_(
                wi_capped_expenses,
                tax_unit("cdcc_credit_earned_income_limit", period),
            )
            cdcc_rate = tax_unit("cdcc_rate", period)
            # §71.07(9g)(c)4.: a claimant is subject to the special rules in
            # IRC §21(e)(2) and (4), so a married claimant must file jointly
            # unless treated as unmarried.
            eligible = tax_unit("cdcc_filing_status_eligible", period)
            return eligible * wi_relevant_expenses * cdcc_rate * p_wi.fraction
        else:
            # Pre-2024: Wisconsin matches the potential federal credit
            us_cdcc = tax_unit("cdcc_potential", period)
            return us_cdcc * p_wi.fraction
