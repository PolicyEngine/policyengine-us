from policyengine_us.model_api import *


class al_ui_state_average_unemployment_rate(Variable):
    value_type = float
    entity = Person
    label = "Alabama UI state's average unemployment rate"
    unit = "/1"
    documentation = (
        "Average of the seasonally adjusted statewide unemployment rate for "
        "July through September of the year before the benefit year begins, "
        "which sets the number of weeks of regular benefits."
    )
    definition_period = YEAR
    reference = "https://alaleg.gov/files/pdf/SearchableInstruments/2019RS/PrintFiles/SB193-Enr.pdf#page=6"
    defined_for = StateCode.AL

    def formula(person, period, parameters):
        # Ala. Code § 25-4-74(d): the average of the three months of the most
        # recent third calendar quarter. The model applies the previous year's
        # July-September average to every benefit year that begins in the
        # period, so a benefit year that begins after September uses a
        # quarter that is a year old.
        third_quarter_start = period.start.offset(-6, "month")
        rates = [
            parameters(
                third_quarter_start.offset(month, "month")
            ).gov.states.al.dol.unemployment_insurance.state_unemployment_rate
            for month in range(3)
        ]
        # Round to remove floating point error, so a rate that sits exactly on
        # a duration threshold lands in that bracket.
        average_rate = round(sum(rates) / 3, 6)
        return np.full(person.count, average_rate)
