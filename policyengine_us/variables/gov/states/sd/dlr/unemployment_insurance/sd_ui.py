from policyengine_us.model_api import *


class sd_ui(Variable):
    """Annual South Dakota regular unemployment insurance benefit.

    Not modeled: alternate and disability-extended base periods; non-monetary
    eligibility; disqualifications; pension, severance, vacation, holiday,
    workers' compensation, and other offsets; second-benefit-year
    requalification; concurrent-employer wage exclusions; the agency's
    nonstatutory 40-hour partial-benefit test; Extended Benefits; trade and
    training extensions; and work sharing. The annual variable uses parameter
    values in force on January 1, so 2026 applies the $553 maximum weekly
    benefit to every claim although claims effective from July 5, 2026 receive
    up to $575; the maximum benefit amount and waiting week apply per calendar
    year, not per benefit year.

    Microsimulation limitation: claim-specific wage, weekly-earnings, and
    weeks-unemployed inputs default to zero and are not imputed, so this
    program is inert in dataset runs unless those inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "South Dakota Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "sd_ui_monetarily_eligible"
    reference = (
        "https://sdlegislature.gov/api/Statutes/Statute/61-6-1",
        "https://sdlegislature.gov/api/Statutes/Statute/61-6-8",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sd.dlr.unemployment_insurance
        weekly_payable = person("sd_ui_weekly_payable", period)
        maximum_benefit_amount = person("sd_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
