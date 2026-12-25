from policyengine_us.model_api import *


class va_ui(Variable):
    documentation = """
    Annual Virginia regular Unemployment Insurance benefit for one claim.

    Later benefit years. "No individual may receive benefits in a benefit year
    unless, subsequent to the beginning of the immediately preceding benefit
    year during which he received benefits, he performed service for an
    employer as defined in § 60.2-210 for remuneration (i) during thirty days,
    whether or not such days were consecutive, or (ii) for 240 hours, and
    subsequently became totally or partially separated from such employment"
    (Va. Code § 60.2-614). Mark the earlier year in
    unemployment_insurance_received_in_prior_benefit_year, and describe the
    work in va_ui_days_worked_for_one_employer_since_prior_benefit_year,
    va_ui_hours_worked_for_one_employer_since_prior_benefit_year and
    va_ui_separated_from_requalifying_employer, all three for the same
    employer. The defaults describe a first claim. Either count is enough, but
    part of one and part of the other do not add up. A claimant marked as paid
    gets no benefits if the work or the separation is left blank. Where the
    shared input's own notes differ from these, follow these for Virginia.
    - Not read: the test looks at work, not pay. So the model does not use the
      shared inputs for wages since the earlier year or for its weekly benefit
      amount, and a correction to a weekly benefit amount does not change the
      test. Nor does it use unemployment_insurance_has_prior_benefit_year.
    - Which earlier year: the latest one in which Virginia paid the claimant
      any benefits, even one partial payment. If a later year paid nothing,
      look past it: mark the input true and count work from the start of the
      year that paid. The law does not settle that, nor whether a year that
      ended long ago still counts. Counting it is the model's choice.
    - What counts as paid: a combined-wage claim that Virginia paid (20 C.F.R.
      § 616.8(a)); money withheld for child support (§ 60.2-608(D)); and, as
      the model reads 5 U.S.C. §§ 8502(b) and 8521(b), Virginia benefits based
      on federal service. An unpaid waiting week alone does not. Leave out a
      year that another state paid: that is how the model reads § 60.2-205,
      which defines benefits as payments "as provided in this title". Whether
      money kept back to recover an old overpayment counts is not settled.
    - Benefits later repaid: not settled. The model's choice is to count the
      year, unless the claim itself was withdrawn, which 16VAC5-60-10(D) allows
      only after repayment.
    - One employer: the statute says "an employer" and does not settle whether
      jobs can be added up. The Virginia Employment Commission's adjudication
      guide says that the 30 days "must be for a single employer" (PDF page
      51), and it reads the same words in § 60.2-618 as one employer (PDF page
      84). Its page on this test leaves out the 240 hours, which a 1997 act
      added. The U.S. Department of Labor's 2023 comparison of state laws
      lists "30 days or 240 hours of work" and notes "Must be with one
      employer" (Table 3-4, PDF page 9). The model asks for one employer for
      both counts. With several jobs, enter one that meets a count and then
      ended or had its hours cut. It can be an employer from before the
      earlier year: the guide's example is a worker whom the same company
      recalls and lays off again (PDF pages 51 and 52). Decision UI-74-3166
      speaks of "a new employer", but the claimant there had not worked at
      all. All of an employer's workplaces in Virginia are one employer
      (§ 60.2-211(B)). Whether companies under common control are one is not
      settled.
    - First day: count work from the Sunday that began the earlier year. It is
      normally the Sunday of the week the claim was filed, or earlier if the
      state allowed a late filing (16VAC5-60-10(A) and (E)). Counting days in
      that week from before the filing is the model's reading: the guide does
      so for § 60.2-618 (PDF pages 84 and 85).
    - Work to count: days and hours actually worked for pay, part-time work
      while drawing benefits included. "Any part of a day constitutes a day of
      work" (the guide, PDF page 51). Leave out unpaid work. The model also
      leaves out paid leave and days covered only by severance or back pay,
      because the claimant "performed" no service then.
    - Which employers: those that § 60.2-210 covers. Leave out self-employment
      and work for an employer that it does not cover, which can include a
      church, or a farm, household or nonprofit with too little payroll or too
      few workers.
    - Exempt work for a covered employer, such as insurance sales paid only by
      commission or railroad work (§ 60.2-219): not settled. The statute asks
      for a covered employer, and the Commission's web page for "covered
      employment". The model's choice is to leave this work out.
    - Work in another state: not settled. The model's choice is to count it
      only for a company that § 60.2-210 also covers.
    - Federal civilian and military work: on a claim based on it, count the
      service assigned to Virginia (5 U.S.C. §§ 8502(b) and 8521(b)). How to
      count days of military service is not settled; the model uses whatever is
      entered. On any other claim, leaving federal work out is the model's
      choice. va_ui_base_period_wages says which pay to enter for the base
      period.
    - A part-time job that never stopped: count the days and hours worked in it
      since the earlier year began, but it meets the test only once it has
      ended or had its hours cut. That is how the guide reads the same words in
      § 60.2-618 (PDF page 85); applying it here is the model's reading.
    - Separation: the statute does not define it. The Commission's handbook
      says that one can come from a quit, discharge, leave of absence,
      suspension or layoff (PDF page 18). Whether a leave of absence, a
      suspension or a labor dispute counts for this test is not settled; the
      model uses whatever is entered. The Commission's page asks that the
      claimant be unemployed "through no fault of your own". The model leaves
      fault out: § 60.2-614 does not ask about it, and § 60.2-618, which does,
      is not modeled.
    - Last day: enter the days and hours worked up to the latest separation
      from that employer, and leave out any worked after it. The section asks
      for a separation that follows enough work, so being called back later
      does not undo a test already met. And work after a separation that came
      too soon helps only once another separation follows it. If the claimant
      has not been separated from that employer since the earlier year began,
      enter the work done so far and leave the separation false. Benefits for
      weeks back at work depend on the earnings in those weeks.
    - Work after the new claim is filed: count it, up to the same last day.
      That is the model's reading, because the statute sets no end date. If
      later work is what meets the test, count in weeks_unemployed only the
      weeks after the separation, the unpaid waiting week included: the
      handbook asks a claimant to "meet all eligibility requirements" in that
      week (PDF page 8). Whether earlier weeks become payable is not settled;
      leaving them out is the model's choice.
    - A claim that fails the test still starts a benefit year, as the model
      reads § 60.2-206 and the Commission's page, which says that the claimant
      "may monetarily qualify for a new Benefit Year". It lasts 52 weeks, or 53
      if two base periods would otherwise share a quarter. Keep describing the
      same claim until then, unless it is canceled. That takes a written
      request within the appeal period, before the claim has paid anything and
      before any decision on the separation (16VAC5-60-10(D)). For a claimant
      who fails the test, va_ui_monetarily_eligible is false in the model and
      va_ui_weekly_benefit_amount is zero.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own. The model charges a new waiting week and gives a
    new maximum benefit in each one, whatever the claim has already used.
    - The claim history carries over: a later year without its own values
      keeps the last ones entered. For a continuing claim, keep describing the
      same earlier year, and do not mark the claim's own benefit year as an
      earlier one. If the claim had not yet met the test and there has been a
      new separation from the same employer, enter all the work up to it and
      mark the separation true. Or describe another employer whose work now
      meets the test, in all three inputs. If there has been no new
      separation, leave the entries as they are.
    - Enter va_ui_high_quarter_wages, va_ui_second_high_quarter_wages and
      va_ui_base_period_wages again for the new year. Left out, they grow with
      incomes, which can change the weekly benefit amount, the number of weeks
      and the $3,000 test. va_ui_quarters_with_wages and
      va_ui_claim_effective_month keep the last number entered.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and va_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - For a different claim, enter that claim's own history. If the claim
      described before it paid benefits, its benefit year is now the earlier
      one: count work from its start. If it paid nothing, keep the history from
      before it and bring the work and the separation up to date in the same
      way. Enter every history input again, with false or zero for one that
      does not apply: each keeps the last value entered. Set the history inputs
      to false and zero only if Virginia paid no benefits in any earlier year.

    Weekly benefit table. The law fixes the table by the claim's effective date
    (§ 60.2-602). The model reads the table for va_ui_claim_effective_month in
    the simulated year, so some claims that run past January 1 get the wrong
    one. None of this affects the test for a later benefit year.
    - A claim effective from January to June 2026, for its weeks in 2027: the
      weekly benefit amount is $48 too high at every wage level, because 2027
      carries the July 2026 table. Four cells that set the number of weeks also
      differ, by $1 to $90 of base-period wages.
    - A claim effective in 2025, for its weeks in 2026: the model uses a 2026
      table, with a maximum of $430, or $478 if the month entered is 7 or
      later. The claim's own maximum is $378.
    - A claim effective from July 2026, for its weeks in 2027: no error while
      2027 carries the July 2026 table.

    Not modeled: alternate and extended base periods; non-monetary eligibility
    and disqualifications; offsets for pensions, severance, and workers'
    compensation; Extended Benefits, training extensions, and work sharing; the
    waiting-week waiver for employer closure or bankruptcy with unpaid final
    wages; separate weekly wage amounts and allocation across week boundaries;
    and the balance, payments and waiting week that a claim brings from an
    earlier calendar year.

    Microsimulation limitation: the wage and claim-history inputs default to
    zero or false and are not imputed in the national dataset, so the program
    is inert in dataset runs. The claim effective month defaults to January.
    """

    value_type = float
    entity = Person
    label = "Virginia unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "va_ui_monetarily_eligible"
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-602/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-603/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-607/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-612/",
        # The test for a later benefit year
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-614/",
        "https://legacylis.virginia.gov/cgi-bin/legp604.exe?971+ful+CHAP0202",
        "https://oui.doleta.gov/unemploy/pdf/uilawcompar/2023/monetary.pdf#page=9",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-618/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-608/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter2/section60.2-205/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter2/section60.2-206/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter2/section60.2-210/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter2/section60.2-211/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter2/section60.2-219/",
        "https://law.lis.virginia.gov/admincode/title16/agency5/chapter60/section10/",
        "https://vec.virginia.gov/your-unemployment-benefit-rights-and-responsibilities",
        # Guide, PDF pages 40 (paid leave), 51 and 52 (one employer, days), 84 (one
        # employer, days or hours) and 85 (part-time and exempt work)
        "https://vec.virginia.gov/sites/default/files/documents/effectiveUiAdjudication.pdf#page=40",
        "https://vec.virginia.gov/sites/default/files/documents/effectiveUiAdjudication.pdf#page=51",
        "https://vec.virginia.gov/sites/default/files/documents/effectiveUiAdjudication.pdf#page=52",
        "https://vec.virginia.gov/sites/default/files/documents/effectiveUiAdjudication.pdf#page=84",
        "https://vec.virginia.gov/sites/default/files/documents/effectiveUiAdjudication.pdf#page=85",
        # Handbook, PDF pages 8 (waiting week, 2025 maximum) and 18 (separation)
        "https://www.vec.virginia.gov/sites/default/files/documents/VEC%20Claimant%20Handbook.pdf#page=8",
        "https://www.vec.virginia.gov/sites/default/files/documents/VEC%20Claimant%20Handbook.pdf#page=18",
        # Decision UI-74-3166 (work after filing)
        "https://vec.virginia.gov/unemployed/appeals/precedent/miscellaneous",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.va.vec.unemployment_insurance
        weekly_payable = person("va_ui_weekly_payable", period)
        maximum_benefit = person("va_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # Section 607 caps the benefit year in dollars, so reduced partial
        # payments can run past the maximum weeks until that amount is paid.
        weeks_paid = max_(weeks_unemployed - p.duration.waiting_weeks, 0)
        return min_(weekly_payable * weeks_paid, maximum_benefit)
