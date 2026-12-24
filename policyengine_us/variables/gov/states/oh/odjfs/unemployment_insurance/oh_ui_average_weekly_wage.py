from policyengine_us.model_api import *


class oh_ui_average_weekly_wage(Variable):
    value_type = float
    entity = Person
    label = "Ohio UI average weekly wage"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OH
    reference = "https://codes.ohio.gov/ohio-revised-code/section-4141.01"

    def formula(person, period, parameters):
        # ORC 4141.01(O)(2): round down to a whole dollar.
        wages = person("oh_ui_base_period_wages", period)
        weeks = person("oh_ui_qualifying_weeks", period)
        return where(weeks > 0, np.floor(wages / max_(weeks, 1)), 0)
