from policyengine_us.model_api import *


class az_ui(Variable):
    documentation = """
    Annual Arizona regular Unemployment Insurance benefit.

    Later benefit years. A claimant with an earlier benefit year can be paid in
    a later one only if, since that earlier year began and before the new one
    takes effect, the claimant "has performed services whether or not in
    employment as defined in section 23-615 for which wages were payable in an
    amount equal to or in excess of eight times the weekly benefit amount for
    which the individual is otherwise qualified under section 23-779" (A.R.S.
    § 23-771(A)(7)). A claimant who falls short gets no benefits. Enter that
    history in unemployment_insurance_has_prior_benefit_year and
    unemployment_insurance_wages_since_prior_benefit_year;
    unemployment_insurance_received_in_prior_benefit_year also marks an earlier
    year, and insured wages entered in
    unemployment_insurance_insured_wages_since_prior_benefit_year count too.
    The defaults describe a first claim.
    - Which earlier year: one set up under Arizona's law or "the unemployment
      compensation law of any other state", which takes in the District of
      Columbia, Puerto Rico and the Virgin Islands (§ 23-620), even if it paid
      nothing. The statute does not say which year counts when there are
      several; using the one that began most recently is the model's choice. An
      application that set up no benefit year does not count.
    - Weekly benefit amount: the new claim's (Ariz. Admin. Code
      R6-3-1810(I)(2)), which the model computes. If the state later raises it,
      enter the corrected high-quarter wages, and the test rises with it.
      Arizona does not use unemployment_insurance_prior_weekly_benefit_amount.
    - Wages to count: gross wages for work done since that year began, paid or
      still owed, whether or not unemployment insurance covers the job
      (R6-3-1810(B)(1)) and whichever state the work was in. Include part-time
      wages earned while drawing benefits. That year normally began on the
      Sunday of the week its claim was filed (§ 23-609 and R6-3-5475(D)).
    - Wages to leave out: self-employment income (R6-3-1810(B)); pay for work
      done before that year began; tips not reported to the employer in writing
      by the tenth day of the next month (§ 23-622(B)(9)(b)); and pay for
      weekend military drills on no more than one weekend a month
      (§ 23-622(B)(10)). Source-conflict candidate
      us-az:ui-requalifying-self-employment records that the statute itself
      does not name self-employment.
    - Not settled: severance, pay in place of notice, unused leave paid out at
      the end of a job, and awards for time not worked. The rule on wages
      includes payments made on account of the employment relationship and back
      pay awards (R6-3-1705(E)), but the test asks for wages for services
      performed since the earlier year began. Leaving them out is the model's
      suggestion. Final wages, commissions and bonuses for work done since that
      year began do count.
    - Last day: only work before the new benefit year takes effect counts,
      normally work through the Saturday before the week the new claim is
      filed. Later work never counts for that claim. If a later claim is
      allowed, describe that claim; the law does not settle whether the
      claimant can file it before the year just started ends.
    - The claim-history inputs carry over: a later year without its own values
      keeps the last ones entered, in the same dollars. For a claim that
      continues past January 1, keep the history it was filed with, and do not
      mark its own benefit year as an earlier one. Enter its base-period wages
      again too: unlike the wages since the earlier year, they grow with
      incomes when carried over, which can raise the weekly benefit amount and
      so the test. For a different claim, enter that claim's own history, or
      set the history inputs to false and zero if it is a first claim.

    Not modeled: alternate and extended base periods, non-monetary eligibility,
    disqualifications, offsets (including pensions, severance and workers'
    compensation), Extended Benefits, training extensions, work sharing and
    combined-wage claims, though an earlier benefit year on a combined-wage
    claim counts as an earlier year. The annual calculation assumes one claim a
    year and constant weekly earnings. One determination date sets the duration
    tier for all modeled weeks, without tracking mid-spell redeterminations.

    Microsimulation limitation: the wage and claim-history inputs default to
    zero or false and are not imputed in the national dataset, so the program
    is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Arizona Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "az_ui_monetarily_eligible"
    reference = (
        "https://www.azleg.gov/ars/23/00771.htm",
        "https://www.azleg.gov/ars/23/00779.htm",
        "https://www.azleg.gov/ars/23/00780.htm",
        # When an earlier benefit year begins, and which pay counts
        "https://www.azleg.gov/ars/23/00609.htm",
        "https://www.azleg.gov/ars/23/00620.htm",
        "https://www.azleg.gov/ars/23/00622.htm",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R6-3-1810",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R6-3-1705",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R6-3-5475",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.az.des.unemployment_insurance
        weeks_unemployed = person("weeks_unemployed", period)
        weekly_payable = person("az_ui_weekly_payable", period)
        maximum_benefit_amount = person("az_ui_maximum_benefit_amount", period)
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        return min_(weeks_paid * weekly_payable, maximum_benefit_amount)
