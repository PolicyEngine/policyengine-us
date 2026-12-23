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
      enter the corrected high-quarter and base-period wages, and the test
      rises with it. Arizona does not use
      unemployment_insurance_prior_weekly_benefit_amount.
    - Wages to count: gross wages for work done since that year began, paid or
      still owed, whether or not unemployment insurance covers the job
      (R6-3-1810(B)(1)) and whichever state the work was in. Include part-time
      wages earned while drawing benefits. An Arizona benefit year normally
      began on the Sunday of the week its claim was filed (§ 23-609,
      R6-3-5475(D) and R6-3-1301(38)); another state's began on the date that
      state's law sets.
    - Federal work: civilian and military service count, because the statute
      asks for services "whether or not in employment". For military service on
      a claim based on it, enter the pay and allowances in the federal
      schedule that 5 U.S.C. § 8521(a)(2) describes, not actual pay or basic
      pay alone. Use the pay grade at the latest discharge or release, and the
      schedule that applied when the first claim for the new benefit year was
      filed. Using the schedule on any other claim is the model's choice.
    - Wages to leave out: self-employment income (R6-3-1810(B)); pay for work
      done before that year began; tips not reported to the employer in
      writing by the tenth day of the next month (§ 23-622(B)(9)(b)); pay for
      National Guard or reserve drill, training or other activity on no more
      than one weekend a month, or in place of a weekend drill or the
      equivalent (§ 23-622(B)(10)); and the other pay that § 23-622(B) and (D)
      exclude from wages, such as workers' compensation, employer payments for
      medical coverage and pensions, tax-free meals and lodging, and non-cash
      pay for farm work. An employee's own salary deferrals into a retirement
      plan still count (§ 23-622(C)). The statute itself does not name
      self-employment.
    - Not settled: severance, pay in place of notice, unused leave paid out at
      the end of a job, and awards for time not worked. The definition of wages
      that the rule applies to this test takes in payments made on account of
      the employment relationship and back pay awards (R6-3-1810(A) and
      R6-3-1705(E)), which favors counting them. But the statute asks for wages
      for services performed since the earlier year began, and the rule looks
      to services performed in that period (R6-3-1810(C)(2)). Leaving them out
      is the model's suggestion, because a claimant who passes without them
      passes on either reading. Final wages, commissions, bonuses and back pay
      for work done since that year began do count, except any part an award or
      settlement calls exemplary damages or medical expenses
      (R6-3-1705(F)(1)).
    - Last day: only work before the new benefit year takes effect counts,
      normally work through the Saturday before the week the new claim is
      filed. Later work never counts for that claim. The law does not settle
      whether a claim that fails this test starts a benefit year. If it does,
      the next year can start only with a claim filed after that one ends
      (§ 23-609). For a later claim, describe that claim.
    - The claim-history inputs carry over: a later year without its own values
      keeps the last ones entered, in the same dollars. For a claim that
      continues past January 1, keep the history it was filed with, and do not
      mark its own benefit year as an earlier one. Enter
      az_ui_high_quarter_wages and az_ui_base_period_wages again too: unlike
      the wages since the earlier year, they grow with incomes when carried
      over, and higher high-quarter wages can raise the weekly benefit amount
      and so the test. Also enter the new year's own weeks_unemployed, which
      otherwise keeps the last number entered, and
      az_ui_gross_weekly_earnings, which grows with incomes when carried over,
      so enter it even if it has not changed. The model compares the
      base-period wages with the minimum wage of the simulated year, although
      the law uses the one in effect when the claim was filed
      (§ 23-771(A)(6)(a)), so a claim filed in 2026 with high-quarter wages
      from $5,908.50 to $6,103.49 can wrongly show no benefit in 2027. The
      model also charges a new waiting week and gives a new maximum benefit in
      each calendar year, whatever the claim has already used. For a different
      claim, enter that claim's own history. If the claim you described before
      this one set up a benefit year, that year is now the earlier one, even
      if it paid nothing. Enter every history input again, with false or zero
      for one that does not apply: each keeps the last value entered. Set the
      history inputs to false and zero only if no benefit year, in Arizona or
      any other state, came before the claim.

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
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R6-3-1301",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.az.des.unemployment_insurance
        weeks_unemployed = person("weeks_unemployed", period)
        weekly_payable = person("az_ui_weekly_payable", period)
        maximum_benefit_amount = person("az_ui_maximum_benefit_amount", period)
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        return min_(weeks_paid * weekly_payable, maximum_benefit_amount)
