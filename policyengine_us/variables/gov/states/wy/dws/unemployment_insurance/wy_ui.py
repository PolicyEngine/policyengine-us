from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.unemployment_insurance_benefits_already_paid import (
    open_claim_payments,
)


class wy_ui(Variable):
    """Annual Wyoming regular Unemployment Insurance benefits.

    Implements monetary eligibility under W.S. 27-3-306(d), weekly and partial
    benefits under W.S. 27-3-303(a), (c), and the benefit-year dollar cap under
    W.S. 27-3-304. W.S. 27-3-306(c) is repealed, so no waiting week is deducted.

    The minimum and maximum weekly benefit change for benefit years beginning
    on or after July 1 (W.S. 27-3-303(a)), and the minimum base period wages
    are tested in the monetary determination at the beginning of a benefit
    year (W.S. 27-3-402(c)). All three are read on the day of the modeled
    period that unemployment_insurance_benefit_year_start_day gives. Left at
    zero, that day is the period's first day (January 1 for a calendar-year
    period). In a period that starts before a July change, a benefit year that
    began on or after the change reads the earlier amounts unless the input is
    set; in calendar year 2026, a benefit year beginning Sunday, July 5 is day
    186. The amounts begin with benefit years starting July 2, 2023, and
    PolicyEngine-US's CountryTaxBenefitSystem copies each parameter's first
    value back to January 1, 2015, so a start from January 1, 2015 through
    July 1, 2023, in any period that reaches those dates, reads the July 2,
    2023 amounts. For a continuing claim enter the negative start day,
    benefits already paid (including zero), and only the eligible weeks
    remaining in this period. Without the benefits already paid, the claim gets
    its whole maximum benefit.
    Leave wy_ui_high_quarter_wages and wy_ui_base_period_wages out for the new
    year, for everyone, or enter the same amounts for all. With the negative
    start day the model keeps last year's. Without it they grow with incomes,
    as for a new claim.

    Not modeled: alternate and extended base periods, the workers' compensation
    base period, non-monetary eligibility, disqualifications, pension, severance,
    workers' compensation and self-employment offsets, Extended Benefits,
    training extensions, work sharing, the 35-hour full-time rule, combined-wage
    claims, and the contingent fund-solvency reduction because no published
    certification for 2026 was found.

    Microsimulation limitation: the claim-level wage, prior-claim,
    weekly-earnings, and weeks-unemployed inputs default to zero and are not
    imputed, so this program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Wyoming Unemployment Insurance"
    documentation = (
        "Annual Wyoming regular unemployment insurance benefits. The minimum "
        "and maximum weekly benefit and the minimum base-period wages are "
        "read on the day unemployment_insurance_benefit_year_start_day gives, "
        "which covers benefit years beginning within the modeled period and "
        "on or after July 2, 2023; a start from January 1, 2015 through "
        "July 1, 2023 reads the July 2, 2023 amounts. A benefit year that "
        "began before the period uses the original limits less payments "
        "entered in unemployment_insurance_benefits_already_paid."
    )
    unit = USD
    definition_period = YEAR
    defined_for = "wy_ui_monetarily_eligible"
    # PDF pages 37-40, 57
    reference = ("https://wyoleg.gov/statutes/compress/title27.pdf#page=37",)

    def formula(person, period, parameters):
        weekly_payable = person("wy_ui_weekly_payable", period)
        weeks_paid = max_(person("weeks_unemployed", period), 0)
        maximum_benefit_amount = person("wy_ui_maximum_benefit_amount", period)
        paid = max_(open_claim_payments(person, period), 0)
        return min_(weekly_payable * weeks_paid, max_(maximum_benefit_amount - paid, 0))
