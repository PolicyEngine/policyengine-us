from policyengine_us.model_api import *


class sc_ui(Variable):
    """Annual South Carolina regular Unemployment Insurance benefit.

    Not modeled: alternate and extended base periods, combined-wage claims,
    reuse of base-period wages (§ 41-27-150(C)), prior benefit-year
    requalification (§ 41-35-50), seasonal worker adjustments (§ 41-31-52),
    non-monetary eligibility (including the less-than-full-time work
    condition), disqualifications,
    offsets (pensions, severance, workers' compensation and other deductions),
    Extended Benefits and training extensions, or work sharing. One benefit
    year and constant weekly earnings are assumed; claim dates, cross-year
    balances, multiple claims and partial-benefit spells extending beyond
    20 weeks are not modeled. The maximum weekly benefit is parameterized
    at the DEW-published dollar amount rather than deriving its statutory
    statewide-average-wage ceiling.

    Microsimulation limitation: the wage inputs default to 0 and are not
    imputed in the national dataset, so the program is inert in dataset runs
    and produces nonzero benefits only when inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "South Carolina unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "sc_ui_monetarily_eligible"
    reference = (
        "https://www.scstatehouse.gov/code/t41c027.php",
        "https://www.scstatehouse.gov/code/t41c035.php",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sc.dew.unemployment_insurance
        weekly_payable = person("sc_ui_weekly_payable", period)
        maximum_benefit_amount = person("sc_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # § 41-35-110(4): the waiting week is unpaid. As an annual
        # approximation, use the 20-full-benefit-week limit from § 41-35-50.
        weeks_paid = clip(weeks_unemployed - p.waiting_weeks, 0, p.mba.max_weeks)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
