from policyengine_us.model_api import *


class qualified_business_income(Variable):
    value_type = float
    entity = Person
    label = "Qualified business income"
    documentation = (
        "Non-SSTB business income that qualifies for the qualified business "
        "income deduction. Excludes sstb_self_employment_income, which is "
        "tracked separately so the §199A(d)(3) phaseout can apply only to the "
        "SSTB component above the threshold."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=101",
        "https://www.irs.gov/pub/irs-prior/i8995--2025.pdf#page=3",
    )
    defined_for = "business_is_qualified"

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
        # Pro-rate QBI deductions across positive non-SSTB and SSTB income
        # only, so mixed-sign categories do not generate negative shares.
        positive_non_sstb_gross = max_(0, non_sstb_gross)
        positive_sstb_gross = max_(0, sstb_gross)
        positive_gross_total = positive_non_sstb_gross + positive_sstb_gross
        qbi_deductions = add(person, period, p.deduction_definition)
        non_sstb_share = np.divide(
            positive_non_sstb_gross,
            positive_gross_total,
            out=np.zeros_like(positive_gross_total),
            where=positive_gross_total > 0,
        )
        # Preserve losses for tax-unit netting in qbid_amount (Form 8995-A Schedule C).
        non_sstb_qbi = non_sstb_gross - qbi_deductions * non_sstb_share
        return non_sstb_qbi - person("qbi_tip_income_exclusion", period)
