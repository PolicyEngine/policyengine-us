from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories._ordinary_child import (
    ordinary_child_gap,
    protected_child_groups,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.child_buy_in._child_award import (
    award_in_effect,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medicaid_category import (
    MedicaidCategory,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._family_coverage import (
    family_coverage,
)


class medicaid_category_monthly(Variable):
    value_type = Enum
    possible_values = MedicaidCategory
    default_value = MedicaidCategory.NONE
    entity = Person
    definition_period = MONTH
    label = "Medicaid category for the coverage month before take-up"
    documentation = (
        "Apply the worker buy-in and medically needy budgets in their own "
        "months. Other categories follow the annual determination unless a "
        "specific monthly category is reported. Declining worker coverage "
        "preserves an existing protected child buy-in award."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.301",
        "https://www.law.cornell.edu/cfr/text/42/435.831",
        "https://www.law.cornell.edu/cfr/text/42/435.916",
        "https://www.law.cornell.edu/cfr/text/42/435.926",
        "https://www.law.cornell.edu/regulations/oregon/Or-Admin-Code-SS-410-200-0135",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-107",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-107",
        "https://www.law.cornell.edu/regulations/colorado/10-CCR-2505-10-8.100",
    )

    def formula(person, period, parameters):
        year = period.this_year
        annual = person("medicaid_category", year)
        group = annual.possible_values
        # After continuous eligibility ends, use a reported monthly
        # category or reassess the ordinary non-pregnancy pathways.
        renewal = person("medicaid_postpartum_renewal_month", year)
        expired = (renewal > 0) & (period.start.month >= renewal)
        if expired.any():
            renewed = person("medicaid_category_after_postpartum", year)
            annual = annual.copy()
            annual[expired] = renewed[expired]
        # SHO 21-007 Q9. An established pregnancy award does not require
        # another spenddown during the protected period.
        postpartum = renewal > period.start.month
        worker = (annual == group.WORKING_DISABLED_BUY_IN) & ~postpartum
        needy = (annual == group.MEDICALLY_NEEDY) & ~postpartum
        # A TennCare waiver slot confers benefits only in HCBS service months.
        ecf_gap = person.filled_array(False)
        ecf = annual == group.TN_ECF_CHOICES_WORKING_DISABLED
        if ecf.any():
            ecf_gap = ecf & ~person("tn_ecf_choices_worker_eligible", period)
        child = annual == group.CHILD_DISABILITY_BUY_IN
        child_gap = person.filled_array(False)
        if child.any():
            child_gap = child & ~person("medicaid_child_buy_in_active", period)
        covered = parameters(year).gov.hhs.medicaid.eligibility.categories.covered
        child_gap |= ordinary_child_gap(person, period, annual, covered)
        home = annual == group.CHILD_HOME_CARE
        if home.any():
            child_gap |= home & ~person("medicaid_child_home_care_active", period)
        child_gap &= ~postpartum
        ecf_gap &= ~postpartum
        if not (worker | needy | ecf_gap | child_gap).any():
            return annual
        # The annual buy-in indicator means eligible in at least one month.
        # Set it aside only in months when the person cannot buy coverage.
        active = worker & person(
            "is_working_disabled_buy_in_for_medicaid_monthly", period
        )
        fallback = worker & ~active & ("is_medically_needy_for_medicaid" in covered)
        candidate = needy | fallback
        gap = (worker & ~active) | needy | ecf_gap | child_gap
        # Declining a worker purchase does not voluntarily terminate
        # a protected child award (42 CFR 435.926(d)). A fresh financial
        # screen alone cannot establish this protection.
        retained = active & ~person("takes_up_medicaid_buy_in", period)
        if retained.any():
            retained &= award_in_effect(person, period)
        # OAR 410-200-0135(2)(e) forbids reducing existing coverage.
        # A worker or spenddown determination in one month cannot displace
        # protected child coverage. Explicit monthly decisions take priority.
        protected = []
        if (worker | needy).any():
            continuing = (worker | needy) & person(
                "or_medicaid_child_continuous_eligible", period
            )
            protected = list(
                protected_child_groups(
                    person, year, MedicaidCategory, covered, continuing
                )
            )
        if not protected and not (gap | retained).any():
            return annual
        months = (
            person("medicaid_medically_needy_coverage_months", year)
            if candidate.any()
            else person.filled_array(0)
        )
        qualifies = months == MONTHS_IN_YEAR
        partial = candidate & (months > 0) & ~qualifies
        if partial.any():
            # The annual SSI budget covers all twelve months when it passes.
            # Partial coverage must come from the family budget. Carry prior
            # bills and pregnancy protection forward through the selected month.
            current, _ = family_coverage(person, year, parameters, through_month=period)
            qualifies = qualifies | (partial & current)
        # Colorado directs working teenagers to the worker program.
        # Preserve the child route in months without higher-priority coverage.
        child_fallback = ((worker | needy) & gap) | retained
        if child_fallback.any():
            child_fallback &= person("medicaid_child_buy_in_active", period)
        return select(
            [mask for mask, _ in protected]
            + [candidate & qualifies, child_fallback, gap]
            + [annual == value for value in group],
            [category for _, category in protected]
            + [
                MedicaidCategory.MEDICALLY_NEEDY,
                MedicaidCategory.CHILD_DISABILITY_BUY_IN,
                MedicaidCategory.NONE,
            ]
            + list(MedicaidCategory),
            default=MedicaidCategory.NONE,
        )
