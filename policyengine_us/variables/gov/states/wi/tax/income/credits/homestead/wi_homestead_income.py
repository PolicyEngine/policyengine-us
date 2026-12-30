from policyengine_us.model_api import *


class wi_homestead_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin homestead credit income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.wi.gov/TaxForms2021/2021-ScheduleH.pdf",
        "https://www.revenue.wi.gov/TaxForms2022/2022-ScheduleH.pdf",
        "https://www.revenue.wi.gov/TaxForms2023/2023-ScheduleH.pdf#page=4",
        # Wis. Stat. 71.52(4)-(6): household, income and qualifying repayments.
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/viii/52",
        # PDF pages 8, 12-13: claimant/spouse household, qualifying repayments,
        # and exclusion of children's social security and SSI.
        "https://www.revenue.wi.gov/TaxForms2024/2024-ScheduleH-inst.pdf#page=8",
        # PDF pages 11-14: line 8c, the medical care insurance subtraction
        # (pages 11-12), and lines 9d-9j and 11b, nontaxable income added to
        # Wisconsin income (pages 13-14).
        "https://www.revenue.wi.gov/TaxForms2025/2025-ScheduleH-inst.pdf#page=11",
        # Line 7: the income from line 7 of Form 1.
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleH-Inst.pdf#page=11",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.wi.tax.income.credits
        # A household is the claimant and the claimant's spouse (Wis. Stat.
        # 71.52(4)), so household income leaves out a tax unit dependent's
        # income, such as a child's social security, SSI or unemployment
        # compensation. Payments the claimant receives for a dependent, such
        # as child support, count even when recorded on the dependent.
        income = tax_unit_non_dep_add(
            tax_unit,
            period,
            p.homestead.income.sources,
            include_dependents=p.homestead.income.all_member_sources,
        )
        # The filer Social Security source floors combined net benefits at
        # zero for federal taxability. Wisconsin allows qualifying repayments
        # of prior-year nontaxable household income (71.52(6); 2024 Schedule H
        # instructions, page 12). Assume a repayment entered on the filers'
        # own benefits or only as the return's negative total qualifies.
        # Prior inclusion cannot be checked without claim history.
        # Combine spouses first, so repayments already offset by a spouse's
        # positive benefits are not subtracted twice. Leave dependents out.
        net_social_security = tax_unit_non_dep_add(
            tax_unit, period, ["social_security"]
        )
        income += min_(net_social_security, 0)
        # A repayment can be entered as the return's negative total alone. It is
        # the filers' own if nobody else is in the tax unit.
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        own_cents = np.rint(person("social_security", period).astype(float) * 100)
        only_filers = tax_unit.sum(~filer) == 0
        no_own_entry = tax_unit.sum(own_cents != 0) == 0
        not_counted = tax_unit("filer_tax_exempt_social_security", period) == 0
        total = tax_unit("tax_exempt_social_security", period)
        income += where(only_filers & no_own_entry & not_counted, min_(total, 0), 0)
        # Household income starts from Wisconsin adjusted gross income
        # (71.52(6)), Form 1 line 7 (2026 Schedule H instructions, page 11,
        # line 7). The sources start from federal adjusted gross income, so
        # add the Schedule I adjustment (Form 1 line 2) and the Schedule AD
        # additions, and take out the Schedule SB subtractions that 71.52(6)
        # does not add back.
        wi_agi_additions = tax_unit_non_dep_add(
            tax_unit, period, p.homestead.income.wi_agi_additions
        )
        not_added_back = tax_unit_non_dep_add(
            tax_unit, period, p.homestead.income.wi_agi_subtractions
        )
        schedule_i = tax_unit("wi_schedule_i_adjustment", period)
        income = income + schedule_i + wi_agi_additions - not_added_back
        disqualified_losses = tax_unit("wi_homestead_disqualified_losses", period)
        # The $500 deduction is for each dependent under IRC 152; a return on
        # which the claimant (or, if joint, either spouse) can be claimed as a
        # dependent has none (IRC 152(b)(1)), unless the would-be claimant
        # meets the filing exception (Publication 501).
        filer_is_dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        dependents = where(
            filer_is_dependent, 0, tax_unit("tax_unit_dependents", period)
        )
        return income + disqualified_losses - dependents * p.homestead.income.exemption
