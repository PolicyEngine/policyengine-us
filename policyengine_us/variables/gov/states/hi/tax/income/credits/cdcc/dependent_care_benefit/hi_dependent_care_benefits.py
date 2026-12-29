from policyengine_us.model_api import *


class hi_dependent_care_benefits(Variable):
    value_type = float
    entity = TaxUnit
    label = "Hawaii Dependent Care Benefits"
    defined_for = StateCode.HI
    unit = USD
    definition_period = YEAR
    reference = (
        "https://files.hawaii.gov/tax/legal/hrs/hrs_235.pdf#page=46",
        "https://files.hawaii.gov/tax/forms/2022/schx_i.pdf#page=1",
        "https://files.hawaii.gov/tax/forms/2022/n11ins.pdf#page=28",
        "https://files.hawaii.gov/tax/forms/2021/schx_i.pdf#page=2",
        "https://data.capitol.hawaii.gov/sessions/sessionlaws/Years/SLH2021/SLH2021_Act89.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.hi.tax.income.credits.cdcc.dependent_care_benefits
        # Line 11 is the IRC section 129(a)(2)(A) cap as Hawaii adopts it.
        # For 2021 Hawaii followed the IRC as amended as of December 31, 2020
        # (Act 89, SLH 2021), before ARPA section 9632 raised the federal cap
        # to $10,500 ($5,250) for 2021, so the 2021 Schedule X line 11 still
        # reads $5,000 ($2,500).
        if period.start.year == 2021:
            instant_str = "2020-01-01"
        else:
            instant_str = period
        p_irs = parameters(
            instant_str
        ).gov.irs.gross_income.dependent_care_assistance_programs
        # Schedule X PART II:
        # line 2:
        dcb_amount = add(tax_unit, period, ["dependent_care_employer_benefits"])
        # line 3, 4 are ignored, so line 5 = line 2
        # line 6: qualified expenses cover care for any qualifying
        # individual under HRS 235-55.6(b)(1), including a dependent or
        # spouse incapable of self-care, so adult care expenses count.
        # A return on which a filer can be claimed as a dependent has no
        # dependent qualifying individual (hi_cdcc_qualifying_individual), so
        # its childcare expenses do not count.
        dependent_filer = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        childcare_expenses = where(
            dependent_filer, 0, tax_unit("cdcc_qualifying_childcare_expenses", period)
        )
        person = tax_unit.members
        care_expenses = person("care_expenses", period)
        qualifying_person = person("hi_cdcc_qualifying_individual", period)
        qualifying_care_expenses = tax_unit.sum(care_expenses * qualifying_person)
        qualified_expense_amount = childcare_expenses + qualifying_care_expenses
        # line 7 = min(line 5, line 6) = min(line 2, line 6):
        capped_expenses = min_(dcb_amount, qualified_expense_amount)
        # line 8 & line 9:
        # married persons must file a joint return to claim the credit
        # if single, the min will be his/her income
        min_head_spouse_earned = tax_unit("hi_cdcc_min_head_spouse_earned", period)
        # line 10 = min(line 7, line 8, line 9):
        earned_income_cap = min_(capped_expenses, min_head_spouse_earned)
        # line 11: $5,000, or $2,500 if married filing separately and
        # required to enter the spouse's earned income on line 9. IRC
        # 129(a)(2)(C) and HRS 235-55.6(e)(4) treat a separate filer living
        # apart from their spouse as unmarried, so they take the full cap.
        filing_status = tax_unit("filing_status", period)
        treated_as_unmarried = tax_unit("cdcc_treated_as_unmarried", period)
        dcb_baseline = where(
            treated_as_unmarried,
            p_irs.reduction_amount["SINGLE"],
            p_irs.reduction_amount[filing_status],
        )
        # line 12 is ignored, since we do not consider sole proprietorship/partnership
        # line 13 is ignored, since it requires line 12
        # line 14:
        deductible_benefit = min_(earned_income_cap, dcb_baseline)
        # line 15 excluded_benefit = 0 since we ignore line 12
        # line 16 Taxable Benefit is ignored, since we never use it
        # line 17:
        expenses_amount = p.expense_floor.calc(
            tax_unit("hi_cdcc_qualifying_individuals", period)
        )
        # line 18 = line 14 + line 15 = line 14
        # line 19 = line 17 - line 18 = line 17 - line 14
        net_expenses = max_(0, expenses_amount - deductible_benefit)
        # line 20 = line 21 (d) = line 6
        # return line 22 = min(line 19, line 20) since we complete section B
        return min_(net_expenses, qualified_expense_amount)
