from policyengine_us.model_api import *


class fl_ui(Variable):
    documentation = """
    Annual Florida Unemployment Insurance (Reemployment Assistance).
    Implements monetary eligibility, the test for a later benefit year,
    regular weekly benefits, partial benefits, the waiting week and the
    benefit-year maximum benefit amount (MBA), min(BPW / 4, $6,325, maximum
    weeks x WBA). The maximum weeks enter only through the MBA: no separate
    week count limits payments, so weekly payments continue until the MBA is
    paid out.

    Florida has one base period of four quarters (§ 443.036(7)) and no
    alternative or extended base period.

    Later benefit years. "An individual may not receive benefits in a benefit
    year unless, after the beginning of the next preceding benefit year during
    which she or he received benefits, she or he performed service, regardless
    of whether in employment as defined in s. 443.036, and earned remuneration
    for that service of at least 3 times her or his weekly benefit amount as
    determined for her or his current benefit year" (§ 443.091(2)). A claimant
    who falls short gets no benefits, but fl_ui_weekly_benefit_amount stays
    positive, because the pay test is not a condition for setting up the
    benefit year (§§ 443.036(9) and 443.111(2)). Enter that history in
    unemployment_insurance_received_in_prior_benefit_year and
    unemployment_insurance_wages_since_prior_benefit_year; insured wages
    entered in unemployment_insurance_insured_wages_since_prior_benefit_year
    count too. The defaults describe a first claim.
    - Which earlier year: the last one that paid benefits under Florida's law,
      a combined-wage claim that Florida paid included (20 C.F.R. § 616.8(a)).
      If the most recent year paid nothing but an older one did, look past it:
      mark unemployment_insurance_received_in_prior_benefit_year true and
      count pay from the start of the year that paid. That is our reading of
      "during which she or he received benefits"; we found no decision on it.
      A year that paid nothing, or in which the claimant served only the
      unpaid waiting week, does not trigger the test. Because § 443.036(8)
      defines benefits as money payable "as provided in this chapter", we read
      a year that paid only short-time compensation as counting, and another
      state's year as not counting. The law does not settle whether
      a year counts if its benefits were later repaid.
    - Weekly benefit amount: the new claim's, which the model computes. If the
      state later corrects the wages behind it, enter the corrected
      fl_ui_high_quarter_wages, fl_ui_base_period_wages and
      fl_ui_quarters_with_wages, and the test moves with them. Florida
      does not use unemployment_insurance_prior_weekly_benefit_amount.
    - Pay to count: pay for any work done since that year began, in any state,
      whether or not unemployment insurance covers the job. The statute says
      "earned", so include pay that is not yet paid. Include part-time pay
      earned while drawing benefits. That year normally began on the Sunday of
      the week its claim was filed (§ 443.036(9) and Fla. Admin. Code r.
      73B-11.011(16)). The Department of Revenue's employer guide counts from
      the filing date instead; the model follows the statute.
    - Self-employment: include pay for your own services. The statute counts
      service that is not employment. An appellate court left out $40 of a
      $150 payment that covered pool chemicals (666 So. 2d 254, 1996). Its
      reasoning, that the statute looks to the service performed and not the
      expenses incurred, points to leaving out other costs too, but we found
      no decision that does.
    - Pay to leave out: pay for work done before that year began, and any part
      of a payment that covers supplies.
    - Bonuses: include one for work done since that year began. The statute
      does not define remuneration, but § 443.1217(1) names bonuses in
      defining wages.
    - Not settled: severance, vacation, sick and holiday pay, and back pay for
      time not worked. The statute asks for pay for service performed, though
      § 443.1217(1) names back pay awards in defining wages. An appellate
      court counted two weeks' wages in lieu of notice that the agency had
      already assigned to weeks inside the earlier year, and held the agency
      estopped from treating them otherwise (358 So. 2d 115, 1978). The model
      counts whatever is entered.
    - Work after the new claim is filed: the statute sets no end date, so
      count it. If later work is what meets the test, count in
      weeks_unemployed only the weeks from then on, the unpaid waiting week
      included. Whether the earlier weeks become payable is not settled;
      leaving them out is the model's choice.
    - The claim-history inputs carry over: a later year without its own values
      keeps the last ones entered, in the same dollars. For a claim that
      continues past January 1, keep describing the same earlier benefit year,
      add to the total any pay earned after the entry was made, and do not
      mark the claim's own benefit year as an earlier one. Enter
      fl_ui_high_quarter_wages and fl_ui_base_period_wages again too: unlike
      the pay since the earlier year, they grow with incomes when carried
      over, which can raise the weekly benefit amount and so the test. Also
      enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and fl_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed. These
      steps keep this test right, but not the payments: the model charges a
      new waiting week and gives a new maximum benefit in each calendar year,
      whatever the claim has already used. For a different claim, enter that
      claim's own history, or set the history inputs to false and zero if no
      earlier year paid benefits under Florida's law. Enter every history
      input again, with false or zero for one that does not apply: each keeps
      the last value entered.

    Not modeled: non-monetary eligibility (including the less-than-full-time
    requirement for partial unemployment), disqualifications, offsets for
    pensions, severance and workers' compensation, child support withholding,
    Extended Benefits, training extensions, work sharing (short-time
    compensation), combined-wage claims, allocation of irregular pay to weeks
    and quarters, the exclusion from the maximum benefit of wages from an
    employer not yet covered when the benefit year began (§ 443.111(5)(d)),
    and multiple spells or claims spanning benefit years. Assumes one claim
    established in the modeled calendar year and constant weekly earnings
    during the unemployment spell.

    Microsim limitation: the wage, quarter and claim-history inputs default to
    zero or false and are not imputed in the national dataset, so the program
    is inert in dataset runs and produces nonzero benefits only when the wage
    and quarter inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "Florida Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "fl_ui_monetarily_eligible"
    reference = (
        "https://www.flsenate.gov/Laws/Statutes/2026/443.111",
        "https://www.flsenate.gov/Laws/Statutes/2026/443.091",
        "https://www.flsenate.gov/Laws/Statutes/2026/443.036",
        "https://www.flsenate.gov/Laws/Statutes/2026/443.1217",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-73B-11-011",
        # Which pay counts toward the § 443.091(2) test
        "https://static.case.law/so2d/666/cases/0254-01.json",
        "https://static.case.law/so2d/358/cases/0115-01.json",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        # PDF page 2
        "https://floridarevenue.com/Forms_library/current/brochure/rt800001.pdf#page=2",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.states.fl.commerce.unemployment_insurance
        weekly_payable = person("fl_ui_weekly_payable", period)
        mba = person("fl_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # § 443.111(5)(b): weekly payments continue until the maximum benefit
        # amount, which already embeds WBA times maximum weeks, is paid out.
        weeks_paid = max_(weeks_unemployed - p.duration.waiting_weeks, 0)
        return min_(weeks_paid * weekly_payable, mba)
