from policyengine_us.model_api import *


class wv_ui(Variable):
    """Annual West Virginia Unemployment Insurance benefit. Implements the
    monetary test on the base period or alternative base period (W. Va. Code
    §21A-6-1(5), §21A-1A-5), the benefit table weekly rate (§21A-6-10), the
    maximum benefit of 26 times the weekly rate (§21A-6-10(b), §21A-6-13),
    the unpaid one-week waiting period (§21A-6-1(4), §21A-6-2), the partial
    benefit reduction (§21A-6-11), the $61 minimum and weekly rate plus $60
    limit for a claimant not separated from employment (§21A-1A-27(2)), the
    odd-job and bonus path for a separated claimant (§21A-6-10 post-table
    (b)), partial payments after 26 weeks until the balance is exhausted
    (post-table (c)) and, from July 1, 2024, the accepted part-time
    employment rule (§21A-6-1d(g)).

    Each set of inputs describes one claim whose benefit year the simulated
    calendar year covers. weeks_unemployed counts weeks of total or partial
    unemployment as §21A-1A-27 defines them, including weeks that §21A-6-10
    post-table (b) (odd jobs, non-payrolled jobs and non-covered work) or
    §21A-6-1d(g) (accepted part-time employment) pays; weekly earnings are
    the same in every such week, and the claim starts from the full maximum
    benefit amount. A benefit year runs 52 or 53 weeks from the week the
    claim is effective (§21A-1A-8), so it often spans two calendar years,
    but no remaining balance, prior payments or waiting week served before
    January 1 carries into the year: each year's run subtracts a waiting week
    and caps payments at a fresh maximum. A claim crossing January 1 can
    therefore be paid less (a second waiting week) or more (a second
    maximum) across its benefit year than §21A-6-1(4) and §21A-6-13 allow.

    The caller determines which base period applies: the wage and quarter
    inputs describe the regular base period, or the alternative base period
    of §21A-1A-5(b) and §21A-6-1(5) when the claimant is not eligible under
    the regular one. The model does not compare the two periods.

    Parameters are read on January 1 of the simulated year, and mid-year
    changes keep their true effective dates, so a YEAR run applies them from
    the next year. The SB 841 benefit table and the accepted part-time
    employment rule, both effective July 1, 2024, apply from 2025. A 2024 run
    uses WorkForce West Virginia's May 2023 benefit table (Rev. 5.23), dated
    January 1, 2024 because it prints no effective date. It matches, row for
    row, the encoded July 2024 table, which follows the agency tables in
    three SB 841 rows (see rate_table.yaml and the us-wv:ui-rate-table-*
    candidates). The rate table starts in 2024, so
    the model covers 2024 onward; the eligibility, waiting-week and
    maximum-benefit parameters carry their historical start dates.

    Not modeled: extended base periods; §21A-6-1b requalification (wages of
    eight times the prior weekly rate) for a later benefit year; the
    §21A-6-2 new waiting week when a benefit year ends during total
    unemployment; §21A-6-12 suspension of partial benefits while the fund is
    under $5 million; §21A-6-1a seasonal workers; non-monetary eligibility
    (§21A-6-1(1)-(3) and (6), the §21A-6-1d work search and referral
    rules); §21A-6-3 disqualifications; offsets for pensions, wages in lieu
    of notice, vacation pay, workers' compensation and benefits from other
    states; interstate claims, in which West Virginia is the liable state for
    a claimant who lives in another state (the model pays only members of
    West Virginia households); Extended Benefits (§21A-6A), emergency
    (COVID-era) programs and waivers, and training extensions; short-time
    compensation (§21A-6B); and agency tables in force before 2024.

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
        # PDF pages 6 (§21A-6-1), 9 (§21A-6-1d(g)), 10 (§21A-6-10) and 27
        # (§21A-6-10 post-table (b), (c) and (g), effective July 1, 2024)
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=6",
        "https://code.wvlegislature.gov/21A-6-2/",
        "https://code.wvlegislature.gov/21A-6-13/",
        "https://code.wvlegislature.gov/21A-1A-8/",
        "https://code.wvlegislature.gov/21A-1A-27/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wv.workforce.unemployment_insurance
        weekly_payable = person("wv_ui_weekly_payable", period)
        maximum_benefit_amount = person("wv_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # The one-week waiting period is unpaid (§21A-6-1(4), §21A-6-2).
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        # Only the dollar total is capped: §21A-6-10 post-table (c) lets a
        # claimant drawing partial benefits keep receiving payments after 26
        # weeks "until the maximum benefit balance is exhausted", so paid
        # weeks are not capped. The weekly payable amount is assumed the same
        # in every paid week, and each year starts from a full maximum.
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
