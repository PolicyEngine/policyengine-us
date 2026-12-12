from policyengine_us.model_api import *


class mi_ui_max_weeks(Variable):
    value_type = float
    entity = Person
    label = "Michigan UI maximum number of weeks of regular benefits"
    unit = "week"
    definition_period = YEAR
    reference = "https://legislature.mi.gov/Laws/MCL?objectName=MCL-421-27"
    defined_for = StateCode.MI

    def formula_2026(person, period, parameters):
        # MCL 421.27(d) determines duration in half-week increments.
        p = parameters(period).gov.states.mi.uia.unemployment_insurance.mba
        wba = person("mi_ui_weekly_benefit_amount", period)
        bpw = max_(person("mi_ui_base_period_wages", period), 0)
        weeks = p.bpw_fraction * bpw / max_(wba, 1)
        increment = p.weeks_rounding_increment
        rounded_weeks = np.floor(weeks / increment) * increment
        capped_weeks = clip(rounded_weeks, p.min_weeks, p.max_weeks)
        return where(wba > 0, capped_weeks, 0)
