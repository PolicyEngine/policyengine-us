from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class ga_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.GA
    label = "Georgia Medicaid parent and caretaker income limit"
    unit = "/1"
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2162/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2669/",
        # The note under the table leaves out one-person budget groups.
        "https://pamms.dhs.ga.gov/dfcs/medicaid/appendix-a2/2026-family-limits/",
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_14_I",
    )

    def formula(person, period, parameters):
        return ga_parent_limit_for_month(
            person, period.get_subperiods(MONTH)[-1], parameters
        )


def ga_parent_limit_for_month(person, month, parameters):
    """Express the applicable monthly ceiling as a share of the annual guideline."""
    period = month.this_year
    parent = parameters(month).gov.states.ga.dch.medicaid.parent
    if not parent.in_effect:
        return 0
    p = parent.income_limit
    size = person("medicaid_household_size", period)
    extra_members = max_(size - p.amount.thresholds[-1], 0)
    monthly_limit = p.amount.calc(size) + extra_members * p.additional_person
    state_group = person.household("state_group_str", period)
    annual_fpg = fpg(size, state_group, period, parameters)
    categories = parameters(period).gov.hhs.medicaid.eligibility.categories
    higher_group = person.filled_array(False, dtype=bool)
    for group in ("infant", "young_child", "older_child", "pregnant"):
        category = f"is_{group}_for_medicaid"
        if category in categories.covered:
            higher_group = higher_group | person(f"{category}_nfc", period)
    if p.use_published_disregard:
        combined_limit = (
            p.published_with_disregard.calc(size)
            + extra_members * p.published_additional_person
        )
        income_limit = where(higher_group, monthly_limit, combined_limit)
        ratio = income_limit * MONTHS_IN_YEAR / annual_fpg
    else:
        # Candidate: us-ga:medicaid-parent-current-poverty-guideline
        # January and February can still use the prior year's schedule.
        guideline = fpg(
            size,
            state_group,
            period,
            parameters,
            year_lag=month.start.month < p.guideline_start_month,
        )
        disregard = where(higher_group, 0, categories.parent.fpl_disregard)
        ratio = (monthly_limit * MONTHS_IN_YEAR + guideline * disregard) / annual_fpg
    # Appendix A2: "A Budget Group of One does not exist for Parent/Caretaker
    # with Child(ren) Medicaid".
    # Candidate: us-ga:medicaid-parent-one-person-budget-group
    return where(size >= p.amount.thresholds[0], ratio, -np.inf)
