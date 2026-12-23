from policyengine_us.model_api import *


class ia_liheap_fixed_income_only(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Iowa LIHEAP household has fixed income only"
    documentation = (
        "Whether the household has a fixed income source (Social Security, SSI, "
        "Iowa State Supplementary Assistance, pensions including railroad retirement, or veterans' benefits) and no "
        "other income source. In FY26 every recorded source of every member "
        "counts against the household, including two that Iowa leaves out of "
        "countable income but calls not fixed: child support received and FIP. "
        "From FY27 only countable sources do ('no other countable sources of "
        "income'), so child support, FIP and the earnings of members under 18 "
        "no longer cost the household this factor. Under-18 income "
        "is excluded from the countable amount, but a minor's Social Security "
        "still identifies the household's income source: Appendix C records "
        "such payments at $0.00 'to capture source of income for AE fixed "
        "income criteria', and Section 4.40(3)(a) says they 'can still qualify "
        "the household' when that is the only source of income. A household "
        "with no recorded income source is not fixed income only."
    )
    reference = (
        # Section 4.40 item 3a; Definitions, Fixed Income Household; Appendix C
        # notes that alimony, variable annuities, child support and FIP are
        # not fixed income, Pensions and Railroad Retirement rows and Social
        # Security Benefits margin note; Appendix I, Fixed Income Only (no
        # other sources of income).
        # PDF pages 14, 81, 90-92, 98, 109-110, 114, 137
        "https://hhs.iowa.gov/media/17262/download?inline#page=14",
        # FY27: the same sections. PDF pages 16, 28, 89, 100, 106, 110, 123, 147
        "https://hhs.iowa.gov/media/19560/download?inline#page=147",
    )
    defined_for = StateCode.IA

    def formula(spm_unit, period, parameters):
        p_income = parameters(period).gov.states.ia.hhs.liheap.income
        p = p_income.sources
        person = spm_unit.members
        # Definitions, Fixed Income Household (page 81): SSA, SSI, SSDI,
        # veterans' benefits and pensions. Section 4.40(3)(a) (page 14) and
        # Appendix C (page 114): a minor's Social Security still identifies a
        # fixed source, so no age gate applies here.
        fixed = add(spm_unit, period, p.fixed)
        # In FY26 every other recorded source of every member defeats the
        # factor: Appendix I reads "Fixed Income Only (no other sources of
        # income)" (page 137) and the Definitions say "Only mark 'fixed income'
        # when that is the ONLY source(s) of income" (page 81). Appendix C adds
        # that child support (page 92) and FIP (page 98) are not fixed income
        # although neither is counted. Earned and unearned sources are floored
        # per source as in the countable amounts, so a loss (such as a rental
        # loss) cannot cancel another source.
        other_unearned = [source for source in p.unearned if source not in p.fixed]
        other_income = 0
        for source in list(p.earned) + other_unearned:
            other_income = other_income + max_(person(source, period), 0)
        if p_income.fixed_income_countable_only:
            # FY27 Appendix I reads "no other countable sources of income"
            # (page 147). Child support (page 100) and FIP (page 106) are not
            # counted, and neither is the income of members under 18 (section
            # 6.20, page 28; Appendix C, pages 110 and 123).
            is_counted = person("age", period) >= p_income.countable_min_age
            non_fixed = spm_unit.sum(other_income * is_counted)
        else:
            non_fixed = spm_unit.sum(other_income) + add(
                spm_unit, period, p.other_recorded
            )
        return (fixed > 0) & (non_fixed == 0)
