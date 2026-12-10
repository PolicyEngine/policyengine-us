from policyengine_us.model_api import *


class wv_ui(Variable):
    """Annual West Virginia Unemployment Insurance benefit. Implements the
    monetary test (W. Va. Code §21A-6-1(5)), the benefit table weekly rate
    (§21A-6-10), the maximum benefit of 26 times the weekly rate (§21A-6-10(b),
    §21A-6-13), the unpaid one-week waiting period (§21A-6-1(4), §21A-6-2), the
    partial benefit reduction (§21A-6-11) and the part-time employment rule
    (§21A-6-1d(g)).

    Not modeled: the §21A-1A-5(b) alternative base period and the
    §21A-6-1(5) test on it; extended base periods; §21A-6-1b requalification
    (wages of eight times the prior weekly rate) for a later benefit year;
    §21A-6-2 second waiting week when a benefit year ends during total
    unemployment; the §21A-1A-27(2) $61 minimum earnings and the
    separated-or-not distinction between total and partial unemployment;
    §21A-6-12 suspension of partial benefits while the fund is under
    $5 million; §21A-6-1a seasonal workers; non-monetary eligibility
    (§21A-6-1(1)-(3) and (6), the §21A-6-1d work search and referral
    rules); §21A-6-3 disqualifications; offsets for pensions, wages in lieu
    of notice, vacation pay, workers' compensation and benefits from other
    states; Extended Benefits (§21A-6A) and training extensions; short-time
    compensation (§21A-6B); and the agency's tables in force before the
    July 1, 2024 statutory table, which the parameter backdates.

    Microsimulation limitation: the wage and quarter inputs (base period
    wages, quarters with wages and weekly earnings) default to 0 and are not
    imputed in the national dataset, so the program is inert in dataset runs
    and produces nonzero benefits only when those inputs are supplied through
    the household calculator.
    """

    value_type = float
    entity = Person
    label = "West Virginia unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "wv_ui_monetarily_eligible"
    reference = (
        # PDF pages 6 (§21A-6-1), 10 (§21A-6-10), 27 (post-table (c))
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=6",
        "https://code.wvlegislature.gov/21A-6-2/",
        "https://code.wvlegislature.gov/21A-6-13/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wv.workforce.unemployment_insurance
        weekly_payable = person("wv_ui_weekly_payable", period)
        maximum_benefit_amount = person("wv_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # The one-week waiting period is unpaid (§21A-6-1(4), §21A-6-2).
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        # Only the dollar total is capped: §21A-6-10 lets a claimant drawing
        # partial benefits keep receiving payments after 26 weeks "until the
        # maximum benefit balance is exhausted", so paid weeks are not capped.
        # The weekly payable amount is assumed the same in every paid week.
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
