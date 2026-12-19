from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.qualified_business_income_deduction.qualified_business_income import (
    qbi_deductions_for_category,
)


class sstb_qualified_business_income(Variable):
    value_type = float
    entity = Person
    label = "SSTB qualified business income"
    documentation = (
        "Qualified business income from a specified service trade or business "
        "(SSTB) under IRC §199A(d)(2). Tracked separately from non-SSTB QBI so "
        "the §199A(d)(3) applicable-percentage phaseout above the threshold can "
        "reduce only the SSTB component."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapB-partVI-sec199A.htm",
        "https://www.ecfr.gov/current/title-26/section-1.199A-3#p-1.199A-3(b)(1)(vi)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.deductions.qbi
        non_sstb_gross = 0
        for var in p.income_definition:
            non_sstb_gross += person(var, period) * person(
                var + "_would_be_qualified", period
            )
        sstb_gross = person("sstb_self_employment_income", period) * person(
            "sstb_self_employment_income_would_be_qualified", period
        )
        # Pro-rate QBI deductions across positive non-SSTB and SSTB income so
        # that mixed-sign categories do not generate negative shares.
        positive_non_sstb_gross = max_(0, non_sstb_gross)
        positive_sstb_gross = max_(0, sstb_gross)
        positive_gross_total = positive_non_sstb_gross + positive_sstb_gross
        sstb_share = np.divide(
            positive_sstb_gross,
            positive_gross_total,
            out=np.zeros_like(positive_gross_total),
            where=positive_gross_total > 0,
        )
        # Preserve losses for tax-unit netting in qbid_amount (Form 8995-A Schedule C).
        return sstb_gross - qbi_deductions_for_category(
            person, period, p.deduction_definition, sstb_share, sstb=True
        )
