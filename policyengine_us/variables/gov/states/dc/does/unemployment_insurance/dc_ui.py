from policyengine_us.model_api import *


class dc_ui(Variable):
    """Annual District of Columbia regular Unemployment Insurance benefit.

    Not modeled: the alternative and extended base periods; non-monetary
    eligibility; disqualifications; pension, severance, workers' compensation,
    and other offsets; Extended Benefits and training extensions; work sharing;
    expired dependent allowances; repeat-benefit-year requalification; and
    within-year changes in weekly earnings. The waiting week is unpaid and is
    deducted. The statute caps total benefit dollars at 26 times the WBA rather
    than limiting the count of partially paid weeks.

    Microsimulation limitation: wage, quarter, weekly-earnings, and weeks-
    unemployed inputs default to zero and are not imputed, so this program is
    inert in dataset runs unless the inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "District of Columbia Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "dc_ui_monetarily_eligible"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-107",
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-109",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.does.unemployment_insurance
        weekly_payable = person("dc_ui_weekly_payable", period)
        weeks_paid = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        maximum_benefit = person("dc_ui_maximum_benefit_amount", period)
        return min_(weekly_payable * weeks_paid, maximum_benefit)
