from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period, reform_changed_variable


def is_set_directly(spm_unit, year, name):
    """Whether someone entered this amount for the year or a reform changed it.

    Core records each input. The size of an amount can't show that it was entered.
    A reform can abolish or neutralize the variable, or give it another formula.
    """
    simulation = spm_unit.simulation
    return any(
        has_input_for_period(simulation, name, period)
        for period in (year, *year.get_subperiods(MONTH))
    ) or reform_changed_variable(simulation.tax_benefit_system, name, year)


def monthly_maximum_payment(spm_unit, month, parameters, one_person=False):
    """The Maximum Aid Payment in force in one month."""
    year = month.this_year
    # Per MPP 82-832.1(d), SSI/SSP recipients are excluded from the AU.
    unit_size = spm_unit("ca_tanf_assistance_unit_size", year)
    if one_person:
        unit_size = np.minimum(unit_size, 1)
    exempt = spm_unit("ca_tanf_exempt", year)
    return maximum_payment(spm_unit, month, parameters, unit_size, exempt)


def maximum_payment(population, month, parameters, unit_size, exempt):
    """The month's Maximum Aid Payment for a unit of this size."""
    p = parameters(month).gov.states.ca.cdss.tanf.cash.monthly_payment
    # NOTE: a unit with no AU members is ineligible (ca_tanf_eligible), so
    # the lookup is floored at one person to keep the table index valid.
    au_size = max_(min_(unit_size, p.max_au_size), 1)
    region1 = population.household("ca_tanf_region1", month.this_year)
    # Indexing on exempt_name works, but not a similar string for region.
    # Use a where instead.
    exempt_name = where(exempt, "exempt", "non_exempt")
    return where(
        region1,
        p.region1[exempt_name][au_size],
        p.region2[exempt_name][au_size],
    )


class ca_tanf_maximum_payment(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs Maximum Aid Payment"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACLs/2024/24-55.pdf#page=7",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
    )

    def formula(spm_unit, period, parameters):
        # Twelve times January's amount. The financial test compares the year's
        # income with it. The grant goes by each month's amount instead, in
        # ca_tanf_grant_before_minimum.
        january = monthly_maximum_payment(spm_unit, period.first_month, parameters)
        return january * MONTHS_IN_YEAR
