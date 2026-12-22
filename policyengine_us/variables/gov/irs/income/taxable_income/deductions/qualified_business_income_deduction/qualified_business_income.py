from policyengine_us.model_api import *

# The passive part of each income source. A source not listed counts as active.
# Farm rent is all passive: farm_rent_income covers only farms in which the
# landowner does not materially participate.
PASSIVE_PARTS = {
    "partnership_s_corp_income": "passive_partnership_s_corp_income",
    "estate_income": "passive_estate_income",
    "farm_rent_income": "farm_rent_income",
}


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
    reference = "https://www.law.cornell.edu/uscode/text/26/199A#c"
    defined_for = "business_is_qualified"

    def formula(person, period, parameters):
        return net_qbi(person, period, parameters)


class passive_qualified_business_income(Variable):
    value_type = float
    entity = Person
    label = "Passive part of qualified business income"
    documentation = (
        "How much of qualified_business_income comes from passive income. The "
        "section 199A(i) minimum deduction counts only the rest, which is income "
        "from businesses in which the taxpayer materially participates. The "
        "passive sources are passive_partnership_s_corp_income, "
        "passive_estate_income and all farm_rent_income. A passive loss makes "
        "this amount negative. All other income counts as active: "
        "self-employment income, farm operations income, rental income, and "
        "partnership, S corporation, estate and trust income not reported as "
        "passive. Rental and self-employment income have no material "
        "participation input, so some passive income counts as active. The "
        "draft instructions for the 2026 Form 8995 leave out all income that is "
        "passive under section 469, which most rental income is. The "
        "deductions for self-employment tax, health insurance and pension "
        "contributions all reduce active income, because they depend on "
        "earnings from work. That is wrong for a general partner who does not "
        "materially participate."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/199A#i",
        # Draft instructions for the 2026 Form 8995, line 16.
        "https://www.irs.gov/pub/irs-dft/i8995--dft.pdf#page=6",
    )
    defined_for = "business_is_qualified"

    def formula(person, period, parameters):
        return net_qbi(person, period, parameters, passive_part=True)


def net_qbi(person, period, parameters, *, sstb=False, passive_part=False):
    # Business income less deductions, or the part of it due to passive income.
    p = parameters(period).gov.irs.deductions.qbi
    non_sstb_gross = 0
    passive = 0
    for var in p.income_definition:
        qualified = person(var + "_would_be_qualified", period)
        non_sstb_gross += person(var, period) * qualified
        if passive_part and var in PASSIVE_PARTS:
            passive += person(PASSIVE_PARTS[var], period) * qualified
    sstb_gross = person("sstb_self_employment_income", period) * person(
        "sstb_self_employment_income_would_be_qualified", period
    )
    deductions = add(person, period, p.deduction_definition)

    def net(non_sstb):
        # Allocate deductions over positive income but preserve losses for netting.
        gross = sstb_gross if sstb else non_sstb
        total = max_(0, non_sstb) + max_(0, sstb_gross)
        share = np.divide(
            max_(0, gross), total, out=np.zeros_like(total), where=total > 0
        )
        return gross - deductions * share

    full = net(non_sstb_gross)
    if not passive_part:
        return full
    return full - net(non_sstb_gross - passive)
