from policyengine_us.model_api import *


class dependent_care_benefits_received_reported(Variable):
    value_type = float
    entity = Person
    label = "Reported dependent care benefits received"
    documentation = (
        "The whole amount of dependent care benefits this person received in "
        "the year, including benefits used from last year (Form 2441 line 13) "
        "and leaving out amounts forfeited or carried forward (line 14). An "
        "amount of zero or more replaces this person's computed "
        "dependent_care_benefits_received. A negative amount, such as the "
        "default -1, means not supplied. Other people keep their computed "
        "amounts. An entry applies only to the year entered."
    )
    unit = USD
    definition_period = YEAR
    default_value = -1
    # Line 15: "Combine lines 12 through 14."
    reference = "https://www.irs.gov/pub/irs-prior/f2441--2025.pdf#page=2"

    def formula(person, period, parameters):
        # A formula stops Core carrying an entry into later years and uprating it.
        return person.empty_array() - 1
