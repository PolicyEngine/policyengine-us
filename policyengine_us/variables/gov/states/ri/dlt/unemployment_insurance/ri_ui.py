from policyengine_us.model_api import *


class ri_ui(Variable):
    """Annual Rhode Island regular unemployment insurance benefit.

    Not modeled: alternate and extended base periods; non-monetary eligibility;
    disqualifications; pension, severance, and workers' compensation offsets;
    Extended Benefits and training extensions; work sharing; lag-day benefits;
    requalification after a preceding benefit year; dependents age 18 or older
    who cannot work because of incapacity; dependency/custody adjudication; and
    the natural-disaster or state-of-emergency waiting-week waiver.

    Microsimulation limitation: the wage and quarter inputs default to 0 and
    are not imputed, so this program is inert in dataset runs unless its direct
    inputs are supplied through the household calculator.
    """

    value_type = float
    entity = Person
    label = "Rhode Island Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-9.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-14.htm",
    )
    defined_for = "ri_ui_monetarily_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ri.dlt.unemployment_insurance
        weekly = person("ri_ui_weekly_payable", period)
        weeks = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        mba = person("ri_ui_maximum_benefit_amount", period)
        # § 28-44-9 caps total benefit dollars, not the count of paid weeks.
        # Dependents' allowances are expressly in addition to that total.
        base_wba = person("ri_ui_weekly_benefit_amount", period)
        full_allowance = person("ri_ui_dependent_allowance", period)
        # Invert weekly = partial base * (1 + allowance / full WBA), so the
        # maximum benefit amount caps base benefits while allowances remain
        # additional under § 28-44-9.
        base_weekly = where(
            base_wba + full_allowance > 0,
            weekly * base_wba / (base_wba + full_allowance),
            0,
        )
        dependent_weekly = weekly - base_weekly
        return min_(base_weekly * weeks, mba) + dependent_weekly * weeks
