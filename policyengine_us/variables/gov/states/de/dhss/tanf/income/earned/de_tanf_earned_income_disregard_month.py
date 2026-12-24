from policyengine_us.model_api import *


class de_tanf_earned_income_disregard_month(Variable):
    value_type = int
    entity = Person
    label = "Month of the Delaware TANF earned income disregard"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=5"
    documentation = (
        "In months 1 to 4 the flat and percentage disregards apply. In months 5 "
        "to 12 only the flat one does, and from month 13 neither does. Enter the "
        "month from the case record for a single month. It then advances by one "
        "each month until December, so enter it again for the next year. A value "
        "entered for a whole year doesn't advance. Zero means that no month was "
        "entered, and both disregards apply. The disregards return after 12 "
        "months without TANF, so enter 1 then. When one household enters a "
        "month, others in the same run read zero for that month."
    )

    def formula(person, period, parameters):
        if period.start.month == 1:
            return 0
        previous = person(
            "de_tanf_earned_income_disregard_month", period.offset(-1, MONTH)
        )
        return where(previous > 0, previous + 1, 0)
