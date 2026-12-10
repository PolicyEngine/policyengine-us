from policyengine_us.model_api import *


class hi_ui(Variable):
    """Annual Hawaii regular Unemployment Insurance benefit for one claim.
    Implements the monetary eligibility tests (HRS § 383-29(a)(5), applied to
    the § 383-22(b) weekly benefit amount), the weekly benefit amount (HRS
    § 383-22(b)), the partial benefit reduction (HRS § 383-23 and the § 383-1
    definition of unemployment), the maximum benefit amount (HRS § 383-24),
    and the unpaid waiting week (HRS § 383-29(a)(4)).

    HRS § 383-24 caps "maximum potential benefits ... in a benefit year" at
    twenty-six times the weekly benefit amount. It limits dollars, not weeks,
    so a partial claimant keeps drawing reduced payments past 26 weeks until
    that amount is used up.

    Each set of inputs describes one claim whose benefit year the simulated
    calendar year covers. Under HRS § 383-1 a benefit year begins on the
    first day of the week a new valid claim is filed and normally lasts 52
    weeks; it lasts 53 weeks if filing would overlap any quarter of the base
    year of a previously filed new claim. The claim starts from the full
    maximum benefit amount, with the same weekly earnings in every week
    claimed. weeks_unemployed counts the
    otherwise eligible weeks of unemployment, as § 383-1 defines it, claimed
    in that benefit year, waiting week included. A benefit year that crosses
    January 1 is not carried across years: a remaining balance, benefits
    already paid or a waiting week already served in the prior year is not
    modeled, so each simulated year starts a new benefit year with a full
    maximum benefit amount and an unserved waiting week.

    Parameters are read on January 1 of the simulated year. Those of the
    statutory regime that 1991 Act 68 began carry its true start date,
    January 5, 1992 (benefit years beginning after January 4, 1992), so a
    YEAR run applies them from 1993. The published maximum weekly benefit
    amount is parameterized from 2020, so 2020 is the first year with
    complete parameters.

    Not modeled: the HRS § 383-1 alternative base period and the § 383-29(a)(5)
    redetermination on it; the § 383-29(a)(5) requalification requirement of
    wages of five times the new weekly benefit amount after a prior benefit
    year; the § 383-29.6 conditions for a partial claim (attachment to a
    regular employer, full-time worker, lack of full-time work); the
    § 383-22(b) annual derivation of the maximum weekly benefit amount from
    the state average weekly wage (only the published dollar amount is
    parameterized) and its application by benefit-year start date rather than
    calendar year; non-monetary eligibility under § 383-29(a)(1)-(3) and (6)
    and § 383-29(b); disqualifications under § 383-30; offsets for pensions,
    separation pay, workers' compensation and temporary disability benefits;
    Extended Benefits, training extensions and work sharing; liable interstate
    claims, which Hawaii pays to claimants who move to another state (the
    model computes Hawaii UI only for households in Hawaii), and combined
    wages from other states; special employment coverage rules, including
    the maritime rule in HRS § 383-3; and the 2020-2021 emergency waiver of
    the waiting week. Under the Governor's emergency authority (the
    supplementary proclamation of March 16, 2020 and Executive Order 20-02),
    DLIR waived the waiting week for otherwise eligible claimants unemployed
    as a result of COVID-19, on claims beginning March 1, 2020. In its
    August 31, 2021 transition notice, DLIR announced that claim
    certifications under a regular claim starting September 11, 2021 would
    again be subject to the waiting week. For claims covered by the waiver,
    the model can understate total benefits by up to one weekly payment,
    depending on the benefit-year cap.

    Microsimulation limitation: the wage inputs (high-quarter and base-period
    wages, quarters with wages, and weekly earnings) default to 0 and are not
    imputed in the national dataset, so the program is inert in dataset runs
    and produces nonzero benefits only when those inputs are supplied through
    the household calculator.
    """

    value_type = float
    entity = Person
    label = "Hawaii unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "hi_ui_monetarily_eligible"
    reference = (
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0024.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0029.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0001.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0003.htm",
        "https://dod.hawaii.gov/hiema/supplementary-proclamation-covid-19/",
        # DLIR COVID-19 fact sheet (August 10, 2020), 7-day waiting-period waiver
        "https://web.archive.org/web/20240315042736/https://labor.hawaii.gov/wp-content/uploads/2020/08/COVID-19-Labor-Benefits-Fact-Sheet-08.10.20.pdf#page=1",
        "https://web.archive.org/web/20250623005634/https://labor.hawaii.gov/state-announces-end-of-all-federal-unemployment-insurance-and-assistance-programs/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.dlir.unemployment_insurance
        weekly_payable = person("hi_ui_weekly_payable", period)
        maximum_benefit_amount = person("hi_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # HRS § 383-29(a)(4): one week of unemployment in the benefit year is
        # an unpaid waiting period.
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        # The same weekly earnings are assumed in every week claimed.
        # Candidate: us-hi:ui-benefit-duration
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
