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
        # PDF pages 13-14: lines 9d-9j and 11b, nontaxable income added to
        # Wisconsin income.
        "https://www.revenue.wi.gov/TaxForms2025/2025-ScheduleH-inst.pdf#page=13",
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
        # For federal taxability, the filer Social Security source floors
        # net title II benefits at zero, and the tier 1 railroad source
        # floors net tier 1 benefits at minus those floored title II
        # benefits. Wisconsin allows qualifying repayments of prior-year
        # nontaxable household income (71.52(6); 2024 Schedule H
        # instructions, page 12). Treat negative net benefits as qualifying
        # repayments; prior inclusion cannot be checked without claim history.
        # Combine spouses first, so repayments already offset by a spouse's
        # positive benefits are not subtracted twice. Leave dependents out.
        # Adding back what each floor removed counts net title II plus net
        # tier 1 benefits.
        net_title_ii = tax_unit_non_dep_add(tax_unit, period, ["social_security"])
        net_tier_1 = tax_unit_non_dep_add(
            tax_unit, period, ["railroad_social_security_equivalent_benefits"]
        )
        income += min_(net_title_ii, 0) + min_(max_(net_title_ii, 0) + net_tier_1, 0)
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
