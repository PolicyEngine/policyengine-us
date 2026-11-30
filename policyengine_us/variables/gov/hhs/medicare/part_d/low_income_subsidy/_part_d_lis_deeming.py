def full_benefit_medicaid_enrolled(person, period):
    """Separate Title XIX enrollment from coverage through state-only routes."""
    enrolled = person("medicaid_enrolled", period)
    state_only_route = enrolled & (
        person("il_hbi_eligible", period)
        | person("ri_medicaid_state_funded_postpartum_eligible", period)
    )
    if not state_only_route.any():
        return enrolled

    # In Illinois and Rhode Island, the state pathway can coexist with a
    # federal category. The federal work requirement applies to that category.
    category = person("medicaid_category", period)
    title_xix = (
        (category != category.possible_values.NONE)
        & person("is_medicaid_immigration_status_eligible", period)
        & ~person("is_medicaid_ineligible_due_to_work_requirement", period)
    )
    return enrolled & (~state_only_route | title_xix)
