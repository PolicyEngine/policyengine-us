from policyengine_us.model_api import *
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
        "specific monthly category is reported. A declined purchase does "
        "not change which category the person qualifies for."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.301",
        "https://www.law.cornell.edu/cfr/text/42/435.831",
        "https://www.law.cornell.edu/cfr/text/42/435.916",
        "https://www.law.cornell.edu/cfr/text/42/435.926",
        "https://www.law.cornell.edu/regulations/colorado/10-CCR-2505-10-8.100",
    )

    def formula(person, period, parameters):
        year = period.this_year
        annual = person("medicaid_category", year)
        group = annual.possible_values
        worker = annual == group.WORKING_DISABLED_BUY_IN
        needy = annual == group.MEDICALLY_NEEDY
        # A TennCare waiver slot confers benefits only in HCBS service months.
        ecf_gap = person.filled_array(False)
        if hasattr(group, "TN_ECF_CHOICES_WORKING_DISABLED"):
            ecf = annual == group.TN_ECF_CHOICES_WORKING_DISABLED
            if ecf.any():
                ecf_gap = ecf & ~person("tn_ecf_choices_worker_eligible", period)
        child = annual == group.CHILD_DISABILITY_BUY_IN
        child_gap = person.filled_array(False)
        if child.any():
            child_gap = child & ~person("medicaid_child_buy_in_active", period)
        home = annual == group.CHILD_HOME_CARE
        if home.any():
            child_gap |= home & ~person("medicaid_child_home_care_active", period)
        if not (worker | needy | ecf_gap | child_gap).any():
            return annual
        # The annual buy-in indicator means eligible in at least one month.
        # Set it aside only in months when the person cannot buy coverage.
        active = worker & person(
            "is_working_disabled_buy_in_for_medicaid_monthly", period
        )
        covered = parameters(year).gov.hhs.medicaid.eligibility.categories.covered
        fallback = worker & ~active & ("is_medically_needy_for_medicaid" in covered)
        candidate = needy | fallback
        gap = (worker & ~active) | needy | ecf_gap | child_gap
        if not gap.any():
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
        child_fallback = (worker | needy) & gap
        if child_fallback.any():
            child_fallback &= person("medicaid_child_buy_in_active", period)
        return select(
            [candidate & qualifies, child_fallback, gap]
            + [annual == value for value in group],
            [
                MedicaidCategory.MEDICALLY_NEEDY,
                MedicaidCategory.CHILD_DISABILITY_BUY_IN,
                MedicaidCategory.NONE,
            ]
            + list(MedicaidCategory),
            default=MedicaidCategory.NONE,
        )
