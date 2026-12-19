from policyengine_us.model_api import *


class mi_ui(Variable):
    """Annual Michigan Unemployment Insurance benefit.

    Not modeled: alternate and extended base periods, prior-claim
    requalification and wage reuse, non-monetary eligibility, disqualifications,
    offsets (pensions, severance, workers' compensation), Extended Benefits,
    training extensions, work sharing, flexible weeks, volunteer firefighter
    earnings exclusion, remuneration lost for reasons other than lack of work,
    or combined-wage claims. The 10-day first-payment review
    hold delays payment but does not forfeit a week, so no waiting week is
    deducted. Dependency is approximated from household structure; prior
    support history and exclusive designation of dependents at claim filing
    are not observed. Kinship is not observed: parents of the spouse,
    siblings and other tax dependents are counted under the child or parent
    tests, and a spouse with no employment income is treated as supported.
    The 2027 state average weekly wage and 2028 and later
    inflation adjustments are not yet published. Unpublished values carry forward.
    One new claim in the model
    year and constant weekly earnings are assumed.

    Microsim limitation: the wage and quarter inputs default to 0 and are not
    imputed in the national dataset, so the program is inert in dataset runs
    and produces nonzero benefits only when inputs are supplied through the
    household calculator.
    """

    value_type = float
    entity = Person
    label = "Michigan unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "mi_ui_monetarily_eligible"
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-27",
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-46",
    )

    def formula_2026(person, period, parameters):
        weekly_payable = person("mi_ui_weekly_payable", period)
        max_weeks = person("mi_ui_max_weeks", period)
        maximum_benefit_amount = person("mi_ui_maximum_benefit_amount", period)
        # MCL 421.27(c)(4): "balance of weeks of benefit payments is reduced by 1 week"
        weeks_paid = clip(person("weeks_unemployed", period), 0, max_weeks)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
