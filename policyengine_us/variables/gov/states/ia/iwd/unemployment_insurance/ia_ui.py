from policyengine_us.model_api import *


class ia_ui(Variable):
    value_type = float
    entity = Person
    label = "Iowa Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ia_ui_monetarily_eligible"
    reference = ("https://www.legis.iowa.gov/docs/code/2026/96.3.pdf",)

    # Not modeled: alternate base periods; second-benefit-year requalification;
    # non-monetary eligibility, disqualifications, and offsets; business-closing
    # benefits; Extended Benefits and training extensions; work sharing; and
    # part-time-worker provisions. Iowa has no waiting week, so none is deducted.
    # Microsimulation limitation: quarterly wage, weekly-earnings, and weeks-
    # unemployed inputs default to 0 and are not imputed, so this program is
    # inert in dataset runs unless the household calculator supplies them.

    def formula(person, period, parameters):
        weekly = person("ia_ui_weekly_payable", period)
        weeks = person("weeks_unemployed", period)
        maximum = person("ia_ui_maximum_benefit_amount", period)
        return min_(weekly * weeks, maximum)
