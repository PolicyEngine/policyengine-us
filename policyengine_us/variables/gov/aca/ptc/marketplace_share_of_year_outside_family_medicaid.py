from policyengine_us.model_api import *


def marketplace_medicaid_fraction(person, period):
    """Share of the year Medicaid displaces Marketplace coverage for each person."""
    part_year = person("medicaid_part_year_family_coverage", period)
    # Family extension months still displace Marketplace coverage when
    # non-MEC Medicaid covers a later month of the same year.
    fraction = person("medicaid_transitional_coverage_fraction", period)
    if (fraction > 0).any():
        part_year = part_year | (
            person("medicaid_enrolled", period)
            & person("medicaid_medically_needy_non_mec", period)
        )
    # The Buy-In fraction already includes any family coverage months.
    buy_in = person("medicaid_part_year_buy_in_fraction", period)
    return max_(where(part_year, fraction, 0), buy_in)


def share_outside_family_medicaid(tax_unit, period, enrollment):
    """Prorate only when every enrollee has the same Medicaid coverage span."""
    person = tax_unit.members
    fraction = marketplace_medicaid_fraction(person, period)
    if not (fraction > 0).any():
        return np.ones(tax_unit.count)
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
    reference = (
        "https://uscode.house.gov/us/usc/t26/s36B/",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-3#c_1",
    )

    def formula(tax_unit, period, parameters):
        return share_outside_family_medicaid(
            tax_unit, period, "is_aca_marketplace_enrollee"
        )
