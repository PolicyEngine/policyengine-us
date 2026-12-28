from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.tax.income.adjusted_gross_income._nj_category_loss_offset import (
    nj_category_line_share,
)


class nj_other_retirement_income_exclusion(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey Other Retirement Income Exclusion"
    unit = USD
    documentation = "New Jersey other retirement income exclusion"
    definition_period = YEAR
    reference = (
        "https://www.state.nj.us/treasury/taxation/pdf/current/1040i.pdf#page=23",
        "https://law.justia.com/codes/new-jersey/2022/title-54a/section-54a-6-15/",
        # P.L.2021, c.129, sec. 2 (N.J.S.A. 54A:6-15(a)(1) and (a)(3))
        "https://pub.njleg.state.nj.us/Bills/2020/PL21/129_.HTM",
        # GIT-1 & 2 (January 2026), Unclaimed Pension Exclusion examples
        "https://www.nj.gov/treasury/taxation/pdf/pubs/tgi-ee/git1&2.pdf#page=25",
        # N.J.S.A. 54A:6-21: 401(k) elective deferrals are not wages
        "https://law.justia.com/codes/new-jersey/title-54a/section-54a-6-21/",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        # Follows Worksheet D and N.J.S.A. 54A:6-15(a) as amended by
        # P.L.2021, c.129.
        p = parameters(period).gov.states.nj.tax.income.exclusions.retirement

        # determine age eligibility for head and spouse
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        age_eligible = person("age", period) >= p.age_threshold
        eligible_person = age_eligible & head_or_spouse

        # Line 1: the maximum exclusion is the filing-status percentage of
        # NJ-1040 line 27, the total income of the head and spouse (a
        # dependent's income goes on the dependent's own return), capped at
        # the filing-status maximum. Where line 27 is $100,000 or less the
        # worksheet enters the full maximum; capping at line 27 instead gives
        # the same line 28b, because line 9 never exceeds line 27 less line
        # 28a.
        fraction = tax_unit("nj_retirement_exclusion_fraction", period)
        filing_status = tax_unit("filing_status", period)
        exclusion_cap = p.max_amount[filing_status]
        total_income = tax_unit_non_dep_add(tax_unit, period, ["nj_total_income"])
        maximum_exclusion = min_(fraction * total_income, exclusion_cap)

        # Lines 2-3: subtract the whole pension exclusion on line 28a,
        # including a blind or disabled spouse's pension; the two exclusions
        # together cannot exceed the maximum (N.J.S.A. 54A:6-15(a)(3)).
        pension_exclusion = tax_unit("nj_pension_retirement_exclusion", period)
        unused_exclusion = max_(0, maximum_exclusion - pension_exclusion)

        # calculate earnings eligibility on the filers' own earnings
        # (Worksheet D lines 4-8), leaving out a dependent's. N.J.S.A.
        # 54A:6-15(a)(1) counts income "from one or more of the sources
        # enumerated in subsections a., b., k. and p. of N.J.S.54A:5-1",
        # each as reported on the return, so a loss in one category does not
        # reduce another (N.J.S.A. 54A:5-2).
        # Line 4 is NJ-1040 line 15: each person's nj_wages, net of 401(k)
        # elective deferrals (N.J.S.A. 54A:6-21) and floored at zero, less
        # any claim of right repayment of wages (N.J.S.A. 54A:5-2; TAM
        # 2011-7).
        wages = tax_unit_non_dep_add(
            tax_unit, period, ["nj_wages"]
        ) - tax_unit_non_dep_add(tax_unit, period, ["nj_claim_of_right_wage_offset"])
        # Line 5 is NJ-1040 line 18, net profits from business (category b).
        # Schedule NJ-BUS-1 Part I nets every business on the return, so on a
        # joint return the spouses' profits and losses net before the line is
        # floored at zero, as nj_gross_income does.
        gross_income = parameters(period).gov.states.nj.tax.income.gross_income
        filer = ~person("is_tax_unit_dependent", period)
        business_net = add(
            person, period, gross_income.loss_eligible_categories.category_b
        )
        business_profits = tax_unit.sum(
            filer * nj_category_line_share(person, period, business_net)
        )
        # Lines 6 and 7 are NJ-1040 lines 21 and 22, partnership (category
        # k) and S corporation (category p) income, each netted over the
        # return and floored at zero.
        partnership_s_corp = tax_unit_non_dep_add(
            tax_unit, period, ["nj_partnership_s_corp_income"]
        )
        earnings = wages + business_profits + partnership_s_corp
        limit = p.other_retirement_income.earned_income_threshold
        earnings_eligible = earnings <= limit

        # Line 9: only income received by a filer aged 62 or older can be
        # excluded (N.J.S.A. 54A:6-15(a)(1); Worksheet D: "If only one spouse
        # is 62 or older, only the income of that spouse can be excluded").
        # That is the age-eligible filers' total income less the part of
        # their own pension already excluded on line 28a.
        eligible_income = tax_unit.sum(
            eligible_person * person("nj_total_income", period)
        )
        eligible_pension = tax_unit.sum(
            eligible_person * person("nj_eligible_pension_income", period)
        )
        eligible_pension_exclusion = min_(
            fraction * eligible_pension, pension_exclusion
        )
        excludable_income = max_(0, eligible_income - eligible_pension_exclusion)
        return earnings_eligible * min_(unused_exclusion, excludable_income)
