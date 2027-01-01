from policyengine_us.model_api import *


def part_year_family_medicaid(person, period):
    """Whether family Medicaid covers some months and a Marketplace plan can
    cover the others."""
    part_year = person("medicaid_part_year_family_coverage", period)
    # The family coverage flag excludes anyone eligible for Medicaid all
    # year, even when a spend-down leaves Marketplace months available.
    reported = person("medicaid_transitional_coverage_fraction", period)
    partial = (reported > 0) & (reported < 1)
    if partial.any():
        part_year = part_year | (
            partial
            & person("is_medicaid_eligible", period)
            & person("takes_up_medicaid_if_eligible", period)
            & ~person("aca_advance_ptc_paid_on_eligible_estimate", period)
        )
    return part_year


def share_outside_family_medicaid(tax_unit, period, enrollment):
    """Prorate only when every enrollee has the same family coverage span."""
    person = tax_unit.members
    part_year = part_year_family_medicaid(person, period)
    if not part_year.any():
        return np.ones(tax_unit.count)
    reported = person("medicaid_transitional_coverage_fraction", period)
    fraction = where(part_year, reported, 0)
    enrolled = person(enrollment, period)
    shortest = tax_unit.min(where(enrolled, fraction, 1))
    longest = tax_unit.max(where(enrolled, fraction, 0))
    # Without dates we cannot align differing counts. Empty units also keep 1.
    return where(shortest == longest, 1 - longest, 1)


class marketplace_share_of_year_outside_family_medicaid(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    unit = "/1"
    label = "Marketplace share of the year outside family Medicaid"
    reference = "https://uscode.house.gov/us/usc/t26/s36B/"

    def formula(tax_unit, period, parameters):
        return share_outside_family_medicaid(
            tax_unit, period, "is_aca_marketplace_enrollee"
        )
