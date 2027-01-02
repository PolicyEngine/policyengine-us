from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.wv.dhhr.ccap.wv_ccap_countable_income import (
    EARNED_SOURCES,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
)


class wv_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "West Virginia CCAP benefit amount"
    definition_period = MONTH
    defined_for = StateCode.WV
    documentation = (
        "When both foster and own children attend care, wv_ccap_eligible "
        "tests the parents' own family. Foster children with a shared "
        "parent ID are tested as one family."
    )
    reference = (
        "https://bfa.wv.gov/media/6766/download?inline#page=29",
        "https://bfa.wv.gov/media/6766/download?inline#page=80",
        "https://bfa.wv.gov/media/39915/download?inline#page=41",
    )

    def formula(spm_unit, period, parameters):
        # Manual §7.2.7.3-7.2.7.4: Monthly Rate = 20 × base daily rate when
        # 13-20 days/month of attendance; per-day billing otherwise.
        # Manual §7.2.7.2: rate supplements (special needs, shift differential)
        # are paid for actual days of care only — the monthly rate does NOT
        # apply to rate supplements.
        # We don't track per-day attendance hours at the moment, so every
        # attended day is paid at the full-day rate; the part-day conversion
        # (§7.2.7.6 — 2/3 rate for 2-4 hrs, 1/3 for < 2 hrs), the full-day
        # 4-hr minimum (§7.2.7.5), the 18-hour daily cap (§7.2.1), and the
        # two-provider-per-child billing rule (§6.4.2, §7.2.3, §7.2.5) are
        # not modeled.
        p = parameters(period).gov.states.wv.dhhr.ccap
        person = spm_unit.members
        monthly_care_days = person(
            "childcare_attending_days_per_month", period.this_year
        )
        in_monthly_range = (monthly_care_days >= p.billing.monthly_rate_min_days) & (
            monthly_care_days <= p.billing.monthly_rate_max_days
        )
        daily_rate = person("wv_ccap_daily_rate", period)
        has_developmental_delay = person("has_developmental_delay", period.this_year)
        special_needs_supplement = where(
            has_developmental_delay, p.supplements.special_needs, 0
        )
        non_trad = person("wv_ccap_non_traditional_hours", period)
        non_trad_supplement = where(non_trad, p.supplements.non_traditional_hours, 0)
        daily_supplement = special_needs_supplement + non_trad_supplement
        pre_subsidy_per_child = person("pre_subsidy_childcare_expenses", period)
        monthly_rate_maximum = (
            daily_rate * p.billing.monthly_rate_max_days
            + daily_supplement * monthly_care_days
        )
        per_day_maximum = person("wv_ccap_daily_benefit", period) * monthly_care_days
        per_child_reimbursement = min_(
            pre_subsidy_per_child,
            where(in_monthly_range, monthly_rate_maximum, per_day_maximum),
        )
        # Manual §§3.2.4.3-4: foster children attending alongside an own
        # child have separate financial eligibility and no fee.
        foster_family = (
            person("wv_ccap_eligible_child", period)
            & person("is_in_foster_care", period)
            & (monthly_care_days > 0)
            & ~person("wv_ccap_family_member", period)
        )
        own = spm_unit.sum(where(foster_family, 0, per_child_reimbursement))
        copay = spm_unit("wv_ccap_copay", period)
        own_benefit = where(
            spm_unit("wv_ccap_eligible", period), max_(own - copay, 0), 0
        )
        if not np.any(foster_family):
            return own_benefit

        # Compare unearned income with Appendix A's rounded limit in annual
        # cents. SSI is the only monthly source.
        sources = [
            s for s in p.income.countable_income.sources if s not in EARNED_SOURCES
        ]
        year = period.this_year
        income = np.zeros(person.count, dtype=np.float64)
        for source in sources:
            monthly = source == "ssi"
            amount = person(source, period if monthly else year)
            cents = np.rint(amount.astype(np.float64) * 100)
            income += cents * MONTHS_IN_YEAR if monthly else cents

        # Manual §3.2.4.3: count a foster sibling once even if both IDs match.
        parents = (person("parent_1_id", year), person("parent_2_id", year))
        rows = np.arange(person.count)
        family_income = income.copy()
        family_size = np.ones(person.count)
        for other in group_member_indices(person.spm_unit):
            shared = np.zeros(person.count, dtype=bool)
            for parent in parents:
                shared |= (parent != 0) & (
                    (parent == parents[0][other]) | (parent == parents[1][other])
                )
            sibling = (
                (other >= 0)
                & (other != rows)
                & foster_family
                & foster_family[other]
                & shared
            )
            family_income += where(sibling, income[other], 0)
            family_size += sibling

        group = person.household("state_group_str", year)
        guideline = fpg(
            family_size,
            group,
            period,
            parameters,
            year_lag=p.income.fpg_year_lag,
        )
        limit = np.floor(
            np.round(guideline / MONTHS_IN_YEAR * p.income.fpl_limit, 2) + 0.5
        )
        paid = foster_family & (family_income <= limit * MONTHS_IN_YEAR * 100)
        shared_tests = spm_unit("wv_ccap_activity_eligible", period) & spm_unit(
            "is_ccdf_asset_eligible", year
        )
        foster_benefit = where(
            shared_tests, spm_unit.sum(where(paid, per_child_reimbursement, 0)), 0
        )
        return own_benefit + foster_benefit
