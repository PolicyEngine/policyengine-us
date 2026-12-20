from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.self_employed_health_insurance_earned_income_limit import (
    form_7206_line_7,
)


class qualified_business_income_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Qualified business income deduction for tax unit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/199A#a",
        "https://www.law.cornell.edu/uscode/text/26/199A#b_1",
        "https://www.irs.gov/pub/irs-prior/p535--2018.pdf",
        "https://www.irs.gov/pub/irs-prior/f8995--2025.pdf",
        "https://www.irs.gov/pub/irs-prior/i8995--2025.pdf#page=4",
        # PDF pages 91-92
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=91",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title26-vol4/pdf/CFR-2025-title26-vol4-sec1-199A-3.pdf#page=3",
    )

    def formula(tax_unit, period, parameters):
        # compute sum of QBID amounts for the head and spouse following
        # logic in 2018 IRS Publication 535, Worksheet 12-A, line 16. The
        # deduction is the taxpayer's, from their own (and, on a joint
        # return, their spouse's) qualified business income; a tax unit
        # dependent with business income takes their deduction on their
        # own return.
        person = tax_unit.members
        filer = ~person("is_tax_unit_dependent", period)
        qbid_amt = person("qbid_amount", period)
        uncapped_qbid = tax_unit.sum(qbid_amt * filer)
        # apply taxinc cap at the TaxUnit level following 26 U.S.C.
        # 199A(a)(2): 20 percent of taxable income over net capital gain
        # (2025 Form 8995 lines 11-14, Form 8995-A lines 33-36)
        taxinc_less_qbid = tax_unit("taxable_income_less_qbid", period)
        netcg_qdiv = tax_unit("section_199a_net_capital_gain", period)
        p = parameters(period).gov.irs.deductions.qbi
        taxinc_cap = p.max.rate * max_(0, taxinc_less_qbid - netcg_qdiv)
        pre_floor_qbid = min_(uncapped_qbid, taxinc_cap)
        if p.deduction_floor.in_effect:
            # Section 199A(i) uses active QBI. Apply the section 199A(d)(3)
            # SSTB exclusion before netting signed active income.
            filing_status = tax_unit("filing_status", period)
            excess = max_(0, taxinc_less_qbid - p.phase_out.start[filing_status])
            length = p.phase_out.length[filing_status]
            reduction = np.divide(
                excess, length, out=np.ones_like(excess, dtype=float), where=length > 0
            )
            applicable_rate = 1 - min_(1, reduction)
            qualified_pass_through = (
                person("business_is_qualified", period)
                & person("partnership_s_corp_income_would_be_qualified", period)
                & ("partnership_s_corp_income" in p.income_definition)
            )
            passive_qbi = where(
                qualified_pass_through,
                person("passive_partnership_s_corp_income", period),
                0,
            )
            active_qbi = person("qualified_business_income", period)
            active_sstb_qbi = person("sstb_qualified_business_income", period)
            if passive_qbi.any():
                active_qbi, active_sstb_qbi = exclude_passive_pass_through_qbi(
                    person, period, p, passive_qbi, active_qbi, active_sstb_qbi
                )
            legacy_sstb = person("business_is_sstb", period)
            non_sstb = where(legacy_sstb, 0, active_qbi)
            sstb = active_sstb_qbi + where(legacy_sstb, active_qbi, 0)
            total_active_qbi = tax_unit.sum(
                (non_sstb + sstb * tax_unit.project(applicable_rate)) * filer
            )
            floor = p.deduction_floor.amount.calc(total_active_qbi)
            return max_(pre_floor_qbid, floor)
        return pre_floor_qbid


def exclude_passive_pass_through_qbi(
    person, period, p, passive_qbi, non_sstb_qbi, sstb_qbi
):
    # Remove passive dollars before the pass-through components are summed
    # in float32. Honor a separately supplied combined amount as well.
    partnership = person("partnership_income", period)
    s_corp = person("s_corp_income", period)
    combined = person("partnership_s_corp_income", period)
    pass_through = where(
        combined == partnership + s_corp,
        partnership.astype(np.float64) + s_corp,
        combined,
    )
    other_gross = np.zeros(person.count, dtype=np.float64)
    for var in p.income_definition:
        if var != "partnership_s_corp_income":
            other_gross = other_gross + person(var, period).astype(np.float64) * person(
                var + "_would_be_qualified", period
            )
    active_gross = (pass_through - passive_qbi) + other_gross
    positive_non_sstb = max_(0, pass_through + other_gross)
    sstb_gross = person("sstb_self_employment_income", period) * person(
        "sstb_self_employment_income_would_be_qualified", period
    )
    positive_sstb = max_(0, sstb_gross)
    positive_total = positive_non_sstb + positive_sstb
    non_sstb_share = np.divide(
        positive_non_sstb,
        positive_total,
        out=np.zeros_like(positive_total),
        where=positive_total > 0,
    )
    sstb_share = np.divide(
        positive_sstb,
        positive_total,
        out=np.zeros_like(positive_total),
        where=positive_total > 0,
    )

    def supplied(var):
        return has_input_for_period(person.simulation, var, period)

    deductions = add(person, period, p.deduction_definition)
    passive_se_tax_deduction = 0
    if "self_employment_tax_ald_person" in p.deduction_definition:
        # Schedule E pools passive income across partnerships and S corps.
        # Use the reported passive/SE overlap when available. Otherwise
        # allocate positive passive income to SE-taxed partnership earnings first.
        partnership_se = max_(
            0, person("partnership_self_employment_net_earnings", period)
        )
        overlap = "eitc_passive_income_also_in_earned_income"
        passive_se_income = (
            max_(0, person(overlap, period))
            if supplied(overlap)
            else max_(0, passive_qbi)
        )
        passive_se_income = where(
            passive_qbi != 0, min_(partnership_se, passive_se_income), 0
        )
        passive_se_tax_deduction = form_7206_line_7(person, period, passive_se_income)
    active_deductions = deductions.astype(np.float64) - passive_se_tax_deduction

    active_non_sstb = active_gross - active_deductions * non_sstb_share
    if supplied("qualified_business_income"):
        active_non_sstb = (
            non_sstb_qbi.astype(np.float64)
            - passive_qbi
            + passive_se_tax_deduction * non_sstb_share
        )
    active_sstb = sstb_qbi
    if not supplied("sstb_qualified_business_income"):
        active_sstb = sstb_gross - active_deductions * sstb_share
    return (
        where(passive_qbi != 0, active_non_sstb, non_sstb_qbi),
        where(passive_qbi != 0, active_sstb, sstb_qbi),
    )
