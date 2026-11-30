from policyengine_us.model_api import *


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
            active_qbi = person("qualified_business_income", period) - passive_qbi
            legacy_sstb = person("business_is_sstb", period)
            non_sstb = where(legacy_sstb, 0, active_qbi)
            sstb = person("sstb_qualified_business_income", period) + where(
                legacy_sstb, active_qbi, 0
            )
            total_active_qbi = tax_unit.sum(
                (non_sstb + sstb * tax_unit.project(applicable_rate)) * filer
            )
            floor = p.deduction_floor.amount.calc(total_active_qbi)
            return max_(pre_floor_qbid, floor)
        return pre_floor_qbid
