from policyengine_us.model_api import *


class fl_ui(Variable):
    """Annual Florida Unemployment Insurance (Reemployment Assistance).
    Implements monetary eligibility, regular weekly benefits, partial
    benefits, the waiting week and the benefit-year maximum benefit amount
    (MBA), min(BPW / 4, $6,325, maximum weeks x WBA). The maximum weeks
    enter only through the MBA: no separate week count limits payments, so
    weekly payments continue until the MBA is paid out.

    Florida has one base period of four quarters (§ 443.036(7)) and no
    alternative or extended base period.

    Not modeled: non-monetary eligibility (including the less-than-full-time
    requirement for partial unemployment), disqualifications, requalification
    for a subsequent benefit year (§ 443.091(2)), offsets for pensions,
    severance and workers' compensation, child support withholding, Extended
    Benefits, training extensions, work sharing (short-time compensation),
    combined-wage claims, allocation of irregular pay to weeks and quarters,
    and multiple spells or claims spanning benefit years. Assumes one claim
    established in the modeled calendar year and constant weekly earnings
    during the unemployment spell.

    Microsim limitation: the wage and quarter inputs default to 0 and are
    not imputed in the national dataset, so the program is inert in dataset
    runs and produces nonzero benefits only when those inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "Florida Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "fl_ui_monetarily_eligible"
    reference = (
        "https://www.flsenate.gov/Laws/Statutes/2026/443.111",
        "https://www.flsenate.gov/Laws/Statutes/2026/443.091",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.states.fl.commerce.unemployment_insurance
        weekly_payable = person("fl_ui_weekly_payable", period)
        mba = person("fl_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # § 443.111(5)(b): weekly payments continue until the maximum benefit
        # amount, which already embeds WBA times maximum weeks, is paid out.
        weeks_paid = max_(weeks_unemployed - p.duration.waiting_weeks, 0)
        return min_(weeks_paid * weekly_payable, mba)
