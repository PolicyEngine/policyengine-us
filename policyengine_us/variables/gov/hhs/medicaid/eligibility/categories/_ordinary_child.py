"""Ordinary child Medicaid decisions that apply to specific months."""

from policyengine_us.model_api import MONTH, has_input_for_period


def child_groups(group):
    return (
        ("is_infant_for_medicaid", group.INFANT),
        ("is_young_child_for_medicaid", group.YOUNG_CHILD),
        ("is_older_child_for_medicaid", group.OLDER_CHILD),
    )


def additional_child_groups(person, year, group, covered):
    """Additional annual routes supported by actual monthly decisions."""
    # Computed monthly categories depend on the annual category. Only read
    # reports supplied directly, never the result of that computation.
    reported = [
        person("medicaid_category_monthly", month)
        for month in year.get_subperiods(MONTH)
        if has_input_for_period(person.simulation, "medicaid_category_monthly", month)
    ]
    protected = person("or_medicaid_child_continuous_months", year) > 0
    if not reported and not protected.any():
        return
    for name, category in child_groups(group):
        if name not in covered:
            continue
        eligible = person.filled_array(False)
        for value in reported:
            eligible |= value == category
        if protected.any():
            eligible |= protected & person(f"{name}_nfc", year)
        yield eligible, category


def ordinary_child_gap(person, period, annual, covered):
    """One reported or protected month cannot establish a full year."""
    gap = person.filled_array(False)
    year = period.this_year
    if has_input_for_period(person.simulation, "medicaid_category", year):
        return gap
    for name, category in child_groups(annual.possible_values):
        child = annual == category
        if child.any():
            gap |= child & ~person(name, year)
    # Deemed newborns can have annual infant coverage independently of
    # the ordinary financial test in models covering that group.
    newborn = "is_deemed_newborn_for_medicaid"
    if newborn in covered and gap.any():
        gap &= ~((annual == annual.possible_values.INFANT) & person(newborn, year))
    if gap.any():
        gap &= ~person("or_medicaid_child_continuous_eligible", period)
    return gap
