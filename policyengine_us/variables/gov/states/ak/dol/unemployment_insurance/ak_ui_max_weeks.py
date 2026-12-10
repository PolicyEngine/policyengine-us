from policyengine_us.model_api import *


class ak_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Alaska UI maximum regular benefit weeks"
    definition_period = YEAR
    defined_for = "ak_ui_monetarily_eligible"
    reference = (
        "https://web.archive.org/web/20260115235544id_/https://codes.findlaw.com/ak/title-23-labor-and-workers-compensation/ak-st-sect-23-20-350/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.duration
        wages = person("ak_ui_base_period_wages", period)
        high = person("ak_ui_high_quarter_wages", period)
        ratio = np.divide(wages, high, out=np.zeros_like(wages), where=high != 0)
        return np.asarray(p.weeks)[
            np.searchsorted(p.ratio_thresholds, ratio, side="right")
        ]
