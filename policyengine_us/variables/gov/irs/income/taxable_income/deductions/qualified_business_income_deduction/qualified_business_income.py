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
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapB-partVI-sec199A.htm",
        "https://www.ecfr.gov/current/title-26/section-1.199A-3#p-1.199A-3(b)(1)(vi)",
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
        non_sstb_share = np.divide(
            positive_non_sstb_gross,
            positive_gross_total,
            out=np.zeros_like(positive_gross_total),
            where=positive_gross_total > 0,
        )
        # Preserve losses for tax-unit netting in qbid_amount (Form 8995-A Schedule C).
        return non_sstb_gross - qbi_deductions_for_category(
            person, period, p.deduction_definition, non_sstb_share
        )


def qbi_deductions_for_category(person, period, definition, share, *, sstb=False):
    pension_name = "self_employed_pension_contribution_ald_person"
    general = [name for name in definition if name != pension_name]
    deduction = add(person, period, general) * share
    if pension_name in definition:
        non_sstb_pension, sstb_pension = pension_deduction_by_qbi_category(
            person, period
        )
        deduction += sstb_pension if sstb else non_sstb_pension
    return deduction


def pension_deduction_by_qbi_category(person, period):
    """Allocate section 404 deductions to the businesses used to compute them."""
    deduction = person("self_employed_pension_contribution_ald_person", period)
    if not np.any(deduction):
        return deduction, deduction

    plan = person("self_employed_pension_plan_business", period)
    businesses = plan.possible_values
    all_plans = plan == businesses.ALL

    # Use modeled profits as weights. Schedule C includes both QBI categories.
    schedule_c = where(
        all_plans | (plan == businesses.SCHEDULE_C),
        max_(0, person("total_self_employment_income", period)),
        0,
    )
    farm = where(
        all_plans | (plan == businesses.SCHEDULE_F),
        max_(0, person("farm_operations_income", period)),
        0,
    )
    partnership = where(
        all_plans | (plan == businesses.PARTNERSHIP),
        max_(0, person("partnership_self_employment_net_earnings", period)),
        0,
    )
    non_sstb_profit = max_(0, person("self_employment_income", period))
    sstb_profit = max_(0, person("sstb_self_employment_income", period))
    positive_schedule_c = non_sstb_profit + sstb_profit
    schedule_c_scale = np.divide(
        schedule_c,
        positive_schedule_c,
        out=np.zeros_like(schedule_c),
        where=positive_schedule_c > 0,
    )
    total = schedule_c + farm + partnership
    deduction_per_dollar = np.divide(
        deduction, total, out=np.zeros_like(deduction), where=total > 0
    )
    non_sstb = (
        schedule_c_scale
        * non_sstb_profit
        * person("self_employment_income_would_be_qualified", period)
        + farm * person("farm_operations_income_would_be_qualified", period)
        + partnership * person("partnership_s_corp_income_would_be_qualified", period)
    )
    sstb = (
        schedule_c_scale
        * sstb_profit
        * person("sstb_self_employment_income_would_be_qualified", period)
    )
    return deduction_per_dollar * non_sstb, deduction_per_dollar * sstb
