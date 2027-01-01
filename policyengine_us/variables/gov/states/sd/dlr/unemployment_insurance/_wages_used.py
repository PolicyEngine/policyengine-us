import numpy as np

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states._ui_wages_left import read_wages_left


def claim_wages(person):
    """Return a reader of the wage inputs that takes the same arguments as person.

    The wages of a claim are fixed when it is filed (SDCL § 61-1-1(2)). A claim that
    began last year has a negative start day. If a wage input has no entry for the new
    year, the model grows last year's amount with incomes, as a new claim would need.
    For the old claim, this reads last year's amount as it was.
    """

    def read(name, period):
        wages = person(name, period)
        simulation = getattr(person, "simulation", None)
        if simulation is None or period.start.year <= FIRST_MODELED_YEAR:
            return wages
        began_last_year = (
            person("unemployment_insurance_benefit_year_start_day", period) < 0
        )
        if not np.any(began_last_year) or has_input_for_period(
            simulation, name, period
        ):
            return wages
        return np.where(began_last_year, person(name, period.last_year), wages)

    return read


def wages_used(person, period, name):
    """The base-period wages that the claim rests on.

    name is the input that holds all the wages. A claimant who falls short of
    the requalifying test has only the wages left after the law takes any away,
    from the input of the same name that ends in "after_removal", or from this one if
    the total shows that nothing was lost (read_wages_left). Both are in double
    precision, so wages that grew into a later year are not rounded up to a cent.
    """
    wages = claim_wages(person)
    names = ("sd_ui_base_period_wages", "sd_ui_high_quarter_wages")
    left = read_wages_left(wages, period, *names)[names.index(name)]
    meets_test = person("sd_ui_meets_requalifying_test", period)
    return np.where(meets_test, wages(name, period), left)
