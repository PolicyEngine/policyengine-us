from policyengine_us.model_api import *


class ok_ui(Variable):
    """Annual Oklahoma regular Unemployment Insurance benefit under the
    Employment Security Act of 1980 (40 O.S.).

    Implements the 40 O.S. 2-207 monetary eligibility tests, the 2-104
    weekly benefit amount with the 2-102 rounding, the 2-105 partial benefit
    and the 1-217 earnings limit, the 1-231 duration schedule, the 2-106
    maximum benefit amount, and the one unpaid waiting week of 2-206.
    Oklahoma law provides no dependents' allowance.

    The waiting week: 2-206 requires "a waiting period of one (1) week", and
    no week counts toward it "If benefits have been paid with respect
    thereto". The Commission says no payment is issued for that week and that
    it "will not subtract from your total benefit amount". The model drops one
    week from weeks_unemployed and leaves the maximum benefit amount whole.

    Weeks paid: 2-106 entitles a claimant "during any benefit year to a total
    amount of benefits" equal to the lesser of its three limits. Section
    1-231(B) says "the duration of benefits is limited to" 16 to 20 weeks,
    which 2-106(1)(c) applies as 16 to 20 times the weekly benefit amount,
    and 1-201(6) refers to "the maximum number of weeks for which benefits
    could be paid to any individual pursuant to Section 2-106". The model
    reads 1-231 as setting that multiple and limits the dollar total only: a
    partial claimant keeps drawing reduced payments past ok_ui_max_weeks
    until the maximum benefit amount is used up. Reading 1-231 as a separate
    limit on the number of payments would instead end a partial claim after
    16 payments.

    Readings: 2-207(B)(2) compares total base-period wages with "the annual
    amount of taxable wages that applies to any calendar year in which the
    claim for unemployment benefits was filed", the taxable wage base of
    1-201(48) and 1-223. The model uses $24,200 for 2026, 41.25% of the
    $58,765.95 average annual wage under Senate Bill 911; the Commission
    publishes $25,000, the base under the earlier 42.5% share (see the
    2026 Oklahoma UI wage-base candidate in source_conflicts/candidates.yaml).
    Under 2-102 and 2-104, the claimant handbook's $14,000 high-quarter example
    gives $608, below the $649 maximum for 2026
    (us-ok:ui-2026-handbook-example-maximum). Duration adds two weeks only
    for each full 15,000 claims above 5,000, as the Commission applies
    1-231(B)(1) (us-ok:ui-duration-claims-increments).

    weeks_unemployed counts weeks of unemployment as 1-217 defines them:
    weeks with no services performed and no wages payable, and weeks of less
    than full-time work with wages payable below the weekly benefit amount
    plus $100. The waiting week is one of them. ok_ui_gross_weekly_earnings
    describes one representative week, applied to every claimed week.

    One claim per year: each year's inputs describe one claim filed in the
    simulated year, whose benefit year that year covers. Nothing carries
    across January 1, so a claim that spans two calendar years is computed
    as if each year began a new benefit year, with a second waiting week and
    a second maximum benefit amount. Parameters are read on January 1 of the
    simulated year. The 2-106 limits follow the conditional factor of the
    calendar year in which the claim is filed, and the 1-231 duration
    applies to claims submitted during a calendar year; the model also keeps
    the maximum weekly benefit amount that 2-104(B) sets for the year of
    filing for the whole claim. Every modeled value from 2025 on takes
    effect on January 1: the published 2027 values apply from 2027, and no
    modeled parameter changes during 2026.

    Not modeled: alternative and extended base periods (2-207(C) and
    1-202.1); the 26 weeks that 1-231(B)(2) provides while weekly continued
    claims exceed 40,000 (the Commission's highest weekly count since 2023 is
    12,138); the 15% loss of wages or hours that 1-217(B)(2) requires for an
    initial claim; the 2-109 requalification for a second benefit year;
    claims whose weeks have different earnings, and the 2-107 rules for a
    week in which work ends or begins; non-monetary eligibility;
    disqualifications; pension, severance, workers' compensation and other
    offsets; combined-wage and interstate claims; Extended Benefits, training
    extensions and work sharing; and benefit-year dates within a calendar
    year.

    Microsimulation limitation: the wage and weekly-earnings inputs default
    to 0 and are not imputed, so this program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Oklahoma Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ok_ui_monetarily_eligible"
    reference = (
        # PDF pages 21, 45, 53-58, 62-63
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.pdf#page=21",
        "https://oklahoma.gov/oesc/individuals/unemployment.html",
        "https://www.oklahoma.gov/content/dam/ok/en/oesc/documents/forms/OES-339.pdf#page=4",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.oesc.unemployment_insurance
        # 40 O.S. 2-206: one unpaid waiting week.
        paid_weeks = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        # 40 O.S. 2-106 limits the total amount of benefits in a benefit year.
        return min_(
            person("ok_ui_weekly_payable", period) * paid_weeks,
            person("ok_ui_maximum_benefit_amount", period),
        )
