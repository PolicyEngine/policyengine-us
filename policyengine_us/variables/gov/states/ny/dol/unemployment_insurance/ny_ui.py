from policyengine_us.model_api import *


class ny_ui(Variable):
    """Annual New York regular Unemployment Insurance benefit.

    Implements monetary eligibility (§ 527), the weekly rate and partial
    benefit (§ 590(5)), the 26-times-rate benefit-year dollar limit (§ 590(4)),
    and the unpaid effective-week waiting period (§ 590(7)). Section 590(4)
    says benefits "shall not be paid in an amount greater than twenty-six
    times" the weekly rate; it limits dollars, not paid weeks. Thus a partial
    claimant may receive payments after 26 claimed weeks until exhausting the
    dollar limit or benefit year.

    One claim per year: annual inputs describe one claim whose 52-week benefit
    year (§ 521) the simulated year covers. Nothing carries across January 1;
    a cross-year claim is treated as a new claim, including a new waiting week
    and maximum amount. Parameters are read on January 1. The October 6, 2025
    $869 maximum therefore first applies to the 2026 YEAR model.

    Not modeled: alternate and extended base periods; § 527(6) subsequent-claim
    work; § 590(12) rate reconsideration; benefit-year dates within a calendar
    year; non-monetary eligibility; disqualifications; pension, severance and
    workers' compensation offsets; Extended Benefits; training extensions;
    work sharing; combined-wage and interstate claims; earnings that vary by
    week; and the unsourced October 2026 maximum. No dependents' allowance was
    found in the sourced Article 18 provisions. Wage inputs default to zero and
    are not imputed, so this program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "New York Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ny_ui_monetarily_eligible"
    reference = (
        "https://www.nysenate.gov/legislation/laws/LAB/521",
        "https://www.nysenate.gov/legislation/laws/LAB/590",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.dol.unemployment_insurance
        claimed = person("weeks_unemployed", period)
        paid_weeks = max_(claimed - p.waiting_weeks, 0)
        payable = person("ny_ui_weekly_payable", period)
        maximum = person("ny_ui_maximum_benefit_amount", period)
        return min_(payable * paid_weeks, maximum)
