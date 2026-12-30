"""Ordinary child Medicaid decisions that apply to specific months."""

from policyengine_us.model_api import MONTH, has_input_for_period


def child_groups(group):
    groups = (
        ("is_infant_for_medicaid", group.INFANT),
        ("is_young_child_for_medicaid", group.YOUNG_CHILD),
        ("is_older_child_for_medicaid", group.OLDER_CHILD),
    )
    if hasattr(group, "OPTIONAL_TARGETED_CHILD"):
        groups += (
            ("is_or_child_for_medicaid_expansion_chip", group.OPTIONAL_TARGETED_CHILD),
        )
    return groups


def prior_oregon_expansion_child(person, year):
    """Keep the established expansion CHIP group through a protected period."""
    prior = year.last_year
    if not all(
        has_input_for_period(person.simulation, name, prior)
        for name in ("medicaid_category", "medicaid_enrolled")
    ):
        return person.filled_array(False)
    previous = person("medicaid_category", prior)
    groups = previous.possible_values
    if not hasattr(groups, "OPTIONAL_TARGETED_CHILD"):
        return person.filled_array(False)
    return (
        (previous == groups.OPTIONAL_TARGETED_CHILD)
        & person("medicaid_enrolled", prior)
        & (person.household("state_code_str", prior) == "OR")
    )


def protected_child_groups(person, year, group, covered, protected):
    """Apply the current age band while preserving expansion CHIP financing."""
    if not protected.any():
        return
    expansion = prior_oregon_expansion_child(person, year)
    for name, category in child_groups(group):
        if name not in covered:
            continue
        if name == "is_or_child_for_medicaid_expansion_chip":
            yield protected & expansion, category
        else:
            yield protected & ~expansion & person(f"{name}_nfc", year), category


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
    yield from protected_child_groups(person, year, group, covered, protected)
    if not reported:
        return
    for name, category in child_groups(group):
        if name not in covered:
            continue
        eligible = person.filled_array(False)
        for value in reported:
            eligible |= value == category
        yield eligible, category


def ordinary_child_gap(person, period, annual, covered):
    """One reported or protected month cannot establish a full year."""
    gap = person.filled_array(False)
    year = period.this_year
    if has_input_for_period(person.simulation, "medicaid_category", year):
        return gap
    for name, category in child_groups(annual.possible_values):
        child = annual == category
        if child.any() and name in covered:
            gap |= child & ~person(name, year)
    # Deemed newborns can have annual infant coverage independently of
    # the ordinary financial test in models covering that group.
    newborn = "is_deemed_newborn_for_medicaid"
    if newborn in covered and gap.any():
        gap &= ~((annual == annual.possible_values.INFANT) & person(newborn, year))
    if gap.any():
        gap &= ~person("or_medicaid_child_continuous_eligible", period)
    return gap
