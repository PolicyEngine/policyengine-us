from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.self_employed_health_insurance_earned_income_limit import (
    form_7206_earned_incomes,
    form_7206_plan_index,
)

# The passive part of each income source. A source not listed counts as active.
# Farm rent is all passive: farm_rent_income covers only farms in which the
# landowner does not materially participate. The section 199A(i) test is material
# participation, so rent from a rental the owner runs is active here even when
# section 469(c)(2) makes the rental passive.
PASSIVE_PARTS = {
    "partnership_s_corp_income": "passive_partnership_s_corp_income",
    "estate_income": "passive_estate_income",
    "farm_rent_income": "farm_rent_income",
    "rental_income": "rental_income_without_material_participation",
    "self_employment_income": "self_employment_income_without_material_participation",
}


class qualified_business_income(Variable):
    value_type = float
    entity = Person
    label = "Qualified business income"
    documentation = (
        "Non-SSTB business income that qualifies for the qualified business "
        "income deduction. Excludes sstb_self_employment_income, which is "
        "tracked separately so the §199A(d)(3) phaseout can apply only to the "
        "SSTB component above the threshold. Each deduction reduces only the "
        "businesses whose income supports it. The regulation shares a "
        "deduction by gross income; the model has no gross receipts, so it "
        "shares by positive net profit, as Form 7206 line 5 does. The pension "
        "deduction follows the profits of the covered businesses. A "
        "deduction with no matching earnings reduces nothing."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapB-partVI-sec199A.htm",
        "https://www.ecfr.gov/current/title-26/section-1.199A-3#p-1.199A-3(b)(1)(vi)",
        # Question 39: S corporation shareholder health insurance.
        "https://www.irs.gov/newsroom/tax-cuts-and-jobs-act-provision-11011-section-199a-qualified-business-income-deduction-faqs",
    )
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
        "passive_estate_income, rental_income_without_material_participation, "
        "self_employment_income_without_material_participation "
        "and all farm_rent_income. The first two follow passive status under "
        "section 469, so rent earned through a partnership, S corporation, "
        "estate or trust can count as passive even when the owner materially "
        "participates in the rental. A passive loss makes this amount negative. "
        "All other income counts as active: remaining self-employment income, farm "
        "operations income, the rest of rental income, and partnership, S "
        "corporation, estate and trust income not reported as passive. "
        "The passive share of positive Schedule C profit bears the same "
        "share of its deductions. Section 199A(i)(2)(B) tests material "
        "participation within the meaning of section 469(h), so rent counts "
        "when the owner meets that test, even when section 469(c)(2) makes the "
        "rental passive. The draft instructions for the 2026 Form 8995 leave "
        "out all income that is passive under section 469. The "
        "passive share of a general partner's self-employment earnings, from "
        "eitc_passive_income_also_in_earned_income, bears the same share of "
        "the partnership's deductions; without that input it bears none. We "
        "found no source that states that split. It is inferred: section 199A(i) "
        "tests each business for material participation, and Reg. "
        "1.199A-3(b)(1)(vi) attributes these deductions to a business. "
        "S corporation health insurance is assumed to belong to an active "
        "business."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/199A#i",
        "https://www.law.cornell.edu/uscode/text/26/469#h",
        # Draft instructions for the 2026 Form 8995, line 16.
        "https://www.irs.gov/pub/irs-dft/i8995--dft.pdf#page=6",
    )
    defined_for = "business_is_qualified"

    def formula(person, period, parameters):
        return net_qbi(person, period, parameters, passive_part=True)


def share(amount, total):
    return np.divide(amount, total, out=np.zeros_like(total), where=total > 0)


def passive_schedule_c_tips(person, period):
    """Identify tips attributable to a wholly passive Schedule C profit."""
    profit = person("self_employment_income", period)
    passive = person("self_employment_income_without_material_participation", period)
    # Rent and S corporation distributions are separate from the tipped
    # work. Keep the existing active allocation if a farm, partnership or
    # active Schedule C business could also have paid the tips.
    return (
        (profit > 0)
        & (profit == passive)
        & (person("farm_operations_income", period) <= 0)
        & (person("partnership_income", period) <= 0)
        & (person("partnership_self_employment_net_earnings", period) <= 0)
        & (
            person("partnership_s_corp_income", period)
            <= person("s_corp_income", period)
        )
    )


def net_qbi(
    person, period, parameters, *, sstb=False, passive_part=False, draw_profits=0
):
    """Business income less deductions, or the passive part of it.

    draw_profits is the part of partnership_s_corp_income whose
    self-employment tax the owners' draw reform adds to the deduction.
    """
    p = parameters(period).gov.irs.deductions.qbi
    # Allocate before qualification. A loss preserves its sign but takes no share.
    other = max_(0, person("self_employment_income", period))
    service = max_(0, person("sstb_self_employment_income", period))
    farm = max_(0, person("farm_operations_income", period))
    partner = max_(0, person("partnership_self_employment_net_earnings", period))
    schedule_c = other + service
    se_total = schedule_c + farm + partner + draw_profits

    tax = pension = health_c = health_f = health_partner = health_corp = 0
    for name in p.deduction_definition:
        if name == "self_employment_tax_ald_person":
            tax = person(name, period)
        elif name == "self_employed_pension_contribution_ald_person":
            pension = person(name, period)
        elif name == "self_employed_health_insurance_ald_person":
            earned = form_7206_earned_incomes(person, period, parameters, draw_profits)
            plan = form_7206_plan_index(person, period, earned)
            health = person(name, period) * (np.choose(plan, earned) > 0)
            health_c, health_f, health_partner, health_corp = (
                health * (plan == i) for i in range(len(earned))
            )
        else:
            raise ValueError(f"No QBI allocation rule for {name}")

    plan = person("self_employed_pension_plan_business", period)
    businesses = plan.possible_values
    all_plans = plan == businesses.ALL
    covered_c = where(
        all_plans | (plan == businesses.SCHEDULE_C),
        max_(0, person("total_self_employment_income", period)),
        0,
    )
    covered_f = farm * (all_plans | (plan == businesses.SCHEDULE_F))
    covered_partner = partner * (all_plans | (plan == businesses.PARTNERSHIP))
    covered = covered_c + covered_f + covered_partner
    pension_c = pension * share(covered_c, covered)
    pension_f = pension * share(covered_f, covered)
    pension_partner = pension * share(covered_partner, covered)

    # Passive classifications never change these earnings or the plan choice,
    # so no part of the Schedule C SSTB amount is passive.
    def schedule_c_deductions(profit):
        return tax * share(profit, se_total) + (pension_c + health_c) * share(
            profit, schedule_c
        )

    partnership = tax * share(partner, se_total) + health_partner + pension_partner
    combined = "partnership_s_corp_income"
    if passive_part:
        overlap = person("eitc_passive_income_also_in_earned_income", period)
        passive_profit = person(PASSIVE_PARTS["self_employment_income"], period)
        deductions = {
            "self_employment_income": schedule_c_deductions(
                np.clip(passive_profit, 0, other)
            ),
            combined: partnership * np.clip(share(overlap, partner), 0, 1),
        }
    else:
        deductions = {
            "self_employment_income": schedule_c_deductions(other),
            "sstb_self_employment_income": schedule_c_deductions(service),
            "farm_operations_income": tax * share(farm, se_total)
            + health_f
            + pension_f,
            combined: partnership + health_corp + tax * share(draw_profits, se_total),
        }

    sources = ["sstb_self_employment_income"] if sstb else p.income_definition
    result = 0
    for source in sources:
        income = PASSIVE_PARTS.get(source) if passive_part else source
        if income:
            qualified = person(source + "_would_be_qualified", period)
            result += (person(income, period) - deductions.get(source, 0)) * qualified
    # Use only identifiable business tips left after the return limits.
    exclusion = person("qbi_tip_income_exclusion", period)
    if passive_part:
        result = result - exclusion * passive_schedule_c_tips(person, period)
    else:
        # The legacy business_is_sstb flag is handled later by qbid_amount.
        service_only = service > 0
        result = result - exclusion * (service_only == sstb)
    return result
