from policyengine_us.model_api import *


class ok_ui(Variable):
    """Annual Oklahoma regular Unemployment Insurance benefit.

    Implements 40 O.S. 2-207 monetary eligibility, 2-104 weekly benefits,
    2-105 partial benefits, 2-106 maximum benefits, and the unpaid waiting
    week in 2-206. Section 2-106 limits the "total amount of benefits" rather
    than the number of reduced payments, so partial claimants may claim more
    weeks than ok_ui_max_weeks until the dollar maximum or benefit year ends.

    One claim per year: inputs describe one claim whose benefit year the
    simulated year covers. Nothing carries across January 1, so a crossing
    claim is treated as a new claim and receives another waiting week and
    maximum. Parameters are read on January 1. The published 2027 amounts
    therefore apply in 2027; no modeled parameter changes during 2026.

    Not modeled: alternative and extended base periods; the live 40,000-claim
    emergency duration trigger and unavailable 13-week continued-claims
    average; the 15% initial-claim hours-or-income-loss test; prior-benefit-
    year requalification; weeks with differing earnings; non-monetary
    eligibility; disqualifications; pension, severance, workers' compensation
    and other offsets; combined-wage and interstate claims; Extended Benefits,
    training extensions, work sharing, and benefit-year dates within a year.
    Oklahoma law supplies no dependents' allowance.

    Microsimulation limitation: wage and weekly-earnings inputs default to 0
    and are not imputed, so this program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Oklahoma Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ok_ui_monetarily_eligible"
    reference = (
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.rtf",
        "https://oklahoma.gov/oesc/individuals/unemployment.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.oesc.unemployment_insurance
        paid_weeks = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        return min_(
            person("ok_ui_weekly_payable", period) * paid_weeks,
            person("ok_ui_maximum_benefit_amount", period),
        )
