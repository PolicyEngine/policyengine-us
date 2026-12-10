from policyengine_us.model_api import *


class al_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Alabama UI maximum number of weeks of regular benefits"
    unit = "week"
    definition_period = YEAR
    reference = (
        "https://alaleg.gov/files/pdf/SearchableInstruments/2019RS/PrintFiles/SB193-Enr.pdf#page=5",
        "https://alabamaretail.org/news/unemployment-comp-weeks-weekly-benefits/",
    )
    defined_for = StateCode.AL

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dol.unemployment_insurance
        rate = person("al_ui_state_average_unemployment_rate", period)
        # Float32 storage turns 0.095 into 0.0949999988; rounding back to four
        # decimals keeps rates on a 0.5 point threshold in their bracket.
        return p.mba.duration_weeks.calc(np.round(rate.astype(np.float64), 4))
