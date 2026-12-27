from policyengine_us.model_api import *


class ks_ui_max_weeks(Variable):
    """Maximum benefit weeks under K.S.A. 44-704(j).

    The statute keys the maximum to the state unemployment rate at the start
    of each benefit year. The annual period reads the rate in effect on
    January 1, and the rate starts on September 5, 2021, when 44-704(j) took
    effect, so 2022 is the first fully supported year.
    """

    value_type = int
    entity = Person
    label = "Kansas UI maximum weeks"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ks.dol.unemployment_insurance.duration
        return p.weeks_by_unemployment_rate.calc(p.unemployment_rate)
