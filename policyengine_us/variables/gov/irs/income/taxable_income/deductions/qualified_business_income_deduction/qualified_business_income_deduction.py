from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.qualified_business_income_deduction.qualified_business_income import (
    passive_schedule_c_tips,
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
        "https://www.law.cornell.edu/uscode/text/26/199A#i",
        "https://www.irs.gov/pub/irs-prior/p535--2018.pdf",
        "https://www.irs.gov/pub/irs-prior/f8995--2025.pdf",
        "https://www.irs.gov/pub/irs-prior/i8995--2025.pdf#page=4",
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
            # Section 199A(i) uses eligible QBI: apply the section 199A(d)(3)
            # SSTB exclusion before netting signed income for the minimum.
            filing_status = tax_unit("filing_status", period)
            excess = max_(0, taxinc_less_qbid - p.phase_out.start[filing_status])
            length = p.phase_out.length[filing_status]
            reduction = np.divide(
                excess, length, out=np.ones_like(excess, dtype=float), where=length > 0
            )
            applicable_rate = 1 - min_(1, reduction)
            qbi = person("qualified_business_income", period)
            # The minimum counts active income only. Subtract the passive part, so
            # that a directly supplied qualified_business_income still counts.
            qbi = qbi - person("passive_qualified_business_income", period)
            # Tips may exhaust active profit, but cannot create an active
            # loss. Preserve any loss that existed before the exclusion.
            ordinary_tips = person("qbi_tip_income_exclusion", period) * (
                person("sstb_self_employment_income", period) <= 0
            )
            # Passive tips already cancel when subtracting passive QBI.
            active_tips = ordinary_tips * ~passive_schedule_c_tips(person, period)
            qbi = qbi + min_(active_tips, max_(0, -qbi))
            legacy_sstb = person("business_is_sstb", period)
            non_sstb = where(legacy_sstb, 0, qbi)
            sstb = person("sstb_qualified_business_income", period) + where(
                legacy_sstb, qbi, 0
            )
            total_qbi = tax_unit.sum(
                (non_sstb + sstb * tax_unit.project(applicable_rate)) * filer
            )
            floor = p.deduction_floor.amount.calc(np.round(total_qbi, 2))
            return max_(pre_floor_qbid, floor)
        return pre_floor_qbid
