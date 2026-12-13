from policyengine_us.model_api import *


class md_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Maryland Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-802.pdf#page=1",
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-803.pdf#page=1",
    )

    def formula(person, period, parameters):
        # The weekly benefit amount evaluates both statutory wage tests when
        # selecting a schedule line. Zero means that no line qualifies.
        return person("md_ui_weekly_benefit_amount", period) > 0
