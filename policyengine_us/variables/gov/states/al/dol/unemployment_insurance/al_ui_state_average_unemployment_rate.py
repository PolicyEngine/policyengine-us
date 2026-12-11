from policyengine_us.model_api import *


class al_ui_state_average_unemployment_rate(Variable):
    value_type = float
    entity = Person
    label = "Alabama UI state's average unemployment rate"
    unit = "/1"
    documentation = (
        "Average of the seasonally adjusted statewide unemployment rate for "
        "July through September of the year before the simulated year. Code "
        "of Ala. § 25-4-74(d) uses the most recently published third-quarter "
        "rate and does not state the date as of which it is read; reading it "
        "on January 1, which gives the prior year's third quarter, is a model "
        "convention. The rate sets the 14 to 20 multiple of the weekly "
        "benefit amount in the dollar maximum benefit amount."
    )
    definition_period = YEAR
    reference = "https://alaleg.gov/files/pdf/SearchableInstruments/2019RS/PrintFiles/SB193-Enr.pdf#page=6"
    defined_for = StateCode.AL

    def formula(person, period, parameters):
        # Ala. Code § 25-4-74(d): the average of the three months of the most
        # recent third calendar quarter "as published". The model reads it on
        # January 1 of the period, a model convention that gives the prior
        # year's July-September average for every claim in the year. Reading
        # it as of each claim's filing date is an interpretation, under which
        # a claim filed after the September data appear uses the current
        # year's quarter.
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
