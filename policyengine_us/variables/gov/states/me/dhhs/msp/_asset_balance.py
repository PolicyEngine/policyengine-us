from policyengine_us.model_api import YEAR, has_input_for_period


def asset_balance(person, period, name):
    # Core stores a monthly observation on a yearly STOCK input as a year
    # starting that month. Prefer that exact input, including a reported zero.
    observation = period.start.period(YEAR)
    if has_input_for_period(person.simulation, name, observation):
        return person(name, observation)
    return person(name, period.this_year)
