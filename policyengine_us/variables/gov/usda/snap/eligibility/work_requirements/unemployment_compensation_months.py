from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def _calculated_months(person, year):
    # Reported unemployment compensation, or modeled state unemployment
    # insurance when none is reported.
    receives = person("total_unemployment_compensation", year) > 0
    weeks = person("weeks_unemployed", year)
    # NOTE: multiplying before dividing keeps whole weeks exact, so 13
    # weeks gives exactly 3 months before rounding up.
    months_from_weeks = np.ceil(
        clip(weeks, 0, WEEKS_IN_YEAR) * MONTHS_IN_YEAR / WEEKS_IN_YEAR
    )
    months = where(weeks > 0, months_from_weeks, MONTHS_IN_YEAR)
    return where(receives, months, 0).astype(int)


def entered_months(person, year):
    """Who has an entry of their own for the year's months."""
    name = "unemployment_compensation_months"
    simulation = person.simulation
    if not has_input_for_period(simulation, name, year):
        return np.zeros(person.count, dtype=bool)
    # A dataset's column, and an array set once the simulation stood, as a
    # reloaded snapshot does, hold everybody's months.
    set_later = getattr(simulation.get_holder(name), "_ltss_set_inputs", None) or ()
    if simulation.is_over_dataset or any(when == year for _, when in set_later):
        return np.ones(person.count, dtype=bool)
    return reported(person, name, year)


def months_of_receipt(person, year):
    """Each person's months, whoever else in the calculation enters theirs.

    Once one person has an entry, Core gives everybody else 0 months
    (PolicyEngine/policyengine-core#810). They keep the calculated months.
    """
    name = "unemployment_compensation_months"
    months = person(name, year)
    entered = entered_months(person, year)
    if entered.all() or not entered.any():
        return months
    return where(entered, months, _calculated_months(person, year))


class unemployment_compensation_months(Variable):
    value_type = int
    entity = Person
    label = "Months with unemployment compensation receipt"
    unit = "month"
    definition_period = YEAR
    documentation = (
        "Number of calendar months in the year in which the person receives "
        "unemployment compensation, for the SNAP work registration exemption "
        "of a person receiving unemployment compensation (7 CFR "
        "273.7(b)(1)(v)). Weeks unemployed are converted to months as "
        "ceil(weeks x 12 / 52), capped at 12. weeks_unemployed is weeks "
        "spent looking for work (CPS ASEC LKWEEKS); for a recipient it "
        "includes the waiting week and any weeks after benefits run out, "
        "so it bounds the weeks paid from above. When unemployment "
        "compensation is positive but weeks_unemployed is 0 (not reported, "
        "as on ACS-based rows until PolicyEngine/microcosm#1022, or a "
        "recipient on temporary layoff who was not looking for work), the "
        "receipt is treated as lasting all 12 months, which was the "
        "model's behavior before months of receipt were modeled."
    )
    reference = "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(b)(1)(v)"

    def formula(person, period, parameters):
        return _calculated_months(person, period)
