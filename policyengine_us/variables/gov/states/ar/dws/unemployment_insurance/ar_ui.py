from policyengine_us.model_api import *


class ar_ui(Variable):
    """Annual Arkansas regular Unemployment Insurance benefits.

    Not modeled: alternate and extended base periods; non-monetary eligibility;
    disqualifications; pension,
    severance, and workers' compensation offsets; seasonal-worker rules;
    Extended Benefits and training extensions; work sharing; and combined-wage
    claims.

    Microsimulation limitation: the wage, quarter, claim-history,
    gross-weekly-earnings, and weeks-unemployed inputs default to zero or false
    and are not imputed, so this program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Arkansas Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ar_ui_monetarily_eligible"
    reference = (
        "https://arkleg.state.ar.us/Home/FTPDocument?path=%2FACTS%2F2023R%2FPublic%2FACT196.pdf#page=2",
        "https://arkleg.state.ar.us/Home/FTPDocument?path=%2FACTS%2F2023R%2FPublic%2FACT587.pdf#page=4",
        "https://dws.arkansas.gov/wp-content/uploads/UI-Handbook-2026-Final.pdf#page=7",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.dws.unemployment_insurance
        weeks_unemployed = max_(person("weeks_unemployed", period), 0)
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        weekly_payable = person("ar_ui_weekly_payable", period)
        maximum_benefit_amount = person("ar_ui_maximum_benefit_amount", period)
        return min_(weeks_paid * weekly_payable, maximum_benefit_amount)
