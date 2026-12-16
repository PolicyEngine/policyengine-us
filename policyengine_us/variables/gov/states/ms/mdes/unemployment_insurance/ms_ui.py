from policyengine_us.model_api import *


class ms_ui(Variable):
    """Annual Mississippi regular Unemployment Insurance benefit under the
    Mississippi Employment Security Law (Miss. Code Ann. Title 71, Ch. 5).
    Implements the § 71-5-511(e) monetary eligibility tests, the § 71-5-503
    weekly benefit amount (1/26 of high-quarter wages, $30 minimum, $235
    maximum), the § 71-5-505(1) partial benefit ($40 earnings disregard), the
    § 71-5-505(1) and § 71-5-511(d) unpaid one-week waiting period, and the
    § 71-5-507 maximum benefit amount (lesser of 26 times the weekly benefit
    amount and one-third of base-period wages). Mississippi has no dependents'
    allowance and no unemployment-rate duration schedule.

    One claim per year: each set of inputs describes one claim whose benefit
    year (§ 71-5-11 B: from the first day of the week of the valid claim to
    the day before the same day of the same month in the next calendar year)
    the simulated calendar year covers. The claim starts from the full
    § 71-5-507 maximum benefit amount, with the weekly benefit amount fixed for
    the benefit year (§ 71-5-503). A balance, prior payments or a served
    waiting week carried across January 1 is not modeled: a claim that spans
    two calendar years is computed as if each year began a new benefit year,
    so year-by-year runs charge a second waiting week and can pay more than
    the § 71-5-507 total for one benefit year.

    weeks_unemployed counts weeks of unemployment as § 71-5-11 Q defines
    them. Under Q(1), these are weeks with no services and no wages payable,
    and weeks of less than full-time work with wages payable below the weekly
    benefit amount plus $40 (the amount as adjusted in § 71-5-505). Leave out
    weeks of voluntary employer payments "in lieu of the worker's regular
    wages" (full wage replacement), which Q(1) excludes. Q(1) says individuals
    receiving voluntary payments "of less than their set full weekly wage",
    and individuals whose weekly hours vary, "resulting in inconsistent weekly
    wages", who receive voluntary payments "for partial wage substitution",
    "may be considered 'unemployed'" but "would be required to report the
    gross amount of the voluntary payments to be treated as wages"; count such
    a week only if it qualifies with those payments included in
    ms_ui_gross_weekly_earnings. S.B. 2124 (2021 Regular Session) § 1 added
    these voluntary-payment sentences, and R(1)'s sentence counting payments
    "in lieu of the employee's regular wages" as wages, effective July 1,
    2021; how earlier law treated such payments is not modeled. The earnings
    input describes one
    representative week of that unemployment, applied to every claimed week,
    so the waiting week and each paid week carry the same earnings; claims
    whose weeks have different earnings are not modeled. MDES Regulation
    313.00 would also count a full-time week with wages below that amount; see
    the source-conflict candidate us-ms:ui-part-total-unemployment-hours.

    Q(3)-(5) address official administrative leave. S.B. 2124 (2021 Regular
    Session) § 1 added them, and its § 6 made the act effective July 1, 2021,
    so they apply from that date. Under Q(3), "Unemployment shall not include
    administrative leave" for a week in which all of these hold: (a) the
    employer "has designated their employee as being on official
    administrative leave"; (b) the leave "is for a specified period of time";
    (c) "There is no apparent permanent job separation"; and (d) the employee
    "has received compensation equal to his or her standard compensation".
    Q(4) is a separate rule: an individual "on official administrative leave,
    as designated by the employer," who "does not receive full compensation in
    line with his or her standard hours or salary" "may be eligible for
    unemployment insurance benefits as partially unemployed for the wages they
    are missing". Q(4) does not carry Q(3)'s specified-period and
    no-separation conditions. Count a week that qualifies under Q(4) in
    weeks_unemployed and enter the leave pay in ms_ui_gross_weekly_earnings.
    Q(5): "Any individual on official administrative leave is required to
    report all compensation received."

    Parameters are read on January 1 of the simulated year. Each value is
    dated at its effective date where a source confirms one, or otherwise at
    an anchor date its file's comment explains; a change effective mid-year
    (such as the $235 maximum for benefit years beginning on or after July 1,
    2009) applies from the next year's run, so 2010 is the first full YEAR
    run.

    Not modeled: the alternate base period MDES describes in its Rapid
    Response guide and extended base periods (§ 71-5-11 A defines only the
    standard base period; source-conflict candidate
    us-ms:ui-alternate-base-period); benefit-year boundaries within the
    calendar year (§ 71-5-11 B's anniversary rule, Regulation 314.00's
    claim-week rule and the "52 consecutive weeks" in MDES's FAQ); the annual
    § 71-5-503 computation of 60% of the state average weekly wage (the $235
    ceiling for benefit years beginning on or after July 1, 2009 is used, the
    maximum MDES publishes); non-monetary eligibility under § 71-5-511(a)-(c)
    (registration, reemployment services, able, available and actively seeking
    work); the § 71-5-511(f) second benefit year requalification (8 times the
    prior weekly benefit amount); the § 71-5-505(2) waiver of the waiting week
    after a presidential major disaster declaration and other emergency
    (COVID-era) waivers; § 71-5-513 disqualifications; offsets, including the
    § 71-5-513 A(6) pension offset; the § 71-5-509 seasonal-worker rules;
    combined-wage claims; liable-state (interstate) claims, since the model
    computes Mississippi UI only for Mississippi residents and so misses a
    nonresident's claim against Mississippi (MDES Interstate Claims;
    Regulation 318.00) and applies Mississippi rules to a resident whose
    base-period wages were earned in another state; Extended Benefits, federal
    emergency programs, training extensions and work sharing.

    Microsim limitation: the wage inputs (high-quarter wages, base-period
    wages, quarters with wages and gross weekly earnings) default to 0 and are
    not imputed in the national dataset, so the program is inert in dataset
    runs and produces nonzero benefits only when those inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "Mississippi Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ms_ui_monetarily_eligible"
    reference = (
        # PDF pages 9, 21-22, 84-86, 88
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=9",
        "https://mdes.ms.gov/unemployment-claims/benefit-information/benefit-eligibility-requirements/",
        "https://mdes.ms.gov/unemployment-claims/claims-information/interstate-claims/",
        "https://mdes.ms.gov/unemployment-faqs/",
        "https://mdes.ms.gov/media/444391/rapidresponseresourcebook_web.pdf#page=23",
        # S.B. 2124 (2021 Regular Session), sections 1 and 6
        "https://billstatus.ls.state.ms.us/documents/2021/html/SB/2100-2199/SB2124SG.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ms.mdes.unemployment_insurance
        weekly_payable = person("ms_ui_weekly_payable", period)
        maximum_benefit_amount = person("ms_ui_maximum_benefit_amount", period)
        # Candidate: us-ms:ui-part-total-unemployment-hours
        weeks_unemployed = person("weeks_unemployed", period)
        # § 71-5-505(1) and § 71-5-511(d): one unpaid waiting week.
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        # § 71-5-507 limits the dollar total, not the count of weeks: the
        # individual "shall be entitled during any benefit year to a total
        # amount of regular benefits equal to twenty-six (26) times his weekly
        # benefit amount or one-third ( ⅓ ) of his total wages for insured
        # work paid during his base period, whichever is the lesser." A
        # partial claimant keeps drawing reduced payments until that total is
        # used up.
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
