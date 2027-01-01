from policyengine_us.model_api import *


class sc_ui(Variable):
    documentation = """
    Annual South Carolina regular Unemployment Insurance benefit.

    Each set of inputs describes one claim whose benefit year the simulated
    calendar year covers. Weekly earnings are the same in every week claimed,
    and the claim starts from the full maximum benefit amount. weeks_unemployed
    counts the weeks claimed, the unpaid waiting week included.

    Later benefit years. A claimant paid benefits in an earlier South Carolina
    benefit year can't be paid in a later one "unless, subsequent to the
    beginning of the next preceding benefit year during which he received
    benefits, he performed "insured work" as defined in Section 41-27-300 and
    earned wages in the employ of a single employer in an amount equal to not
    less than eight times the weekly benefit amount established for the
    individual in the preceding benefit year" (S.C. Code § 41-35-50). One who
    falls short gets no benefits, but failing this test does not change
    sc_ui_weekly_benefit_amount or sc_ui_maximum_benefit_amount. Enter that
    history in
    unemployment_insurance_received_in_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount and
    unemployment_insurance_insured_wages_since_prior_benefit_year. The defaults
    describe a first claim. Where those inputs' own notes differ from these,
    follow these for South Carolina. South Carolina uses neither
    unemployment_insurance_has_prior_benefit_year nor
    unemployment_insurance_wages_since_prior_benefit_year.
    - One employer only: work out the covered pay since that year began
      separately for each employer, and enter only the largest total. Do not
      enter the sum for all employers. For example, for $2,000, $2,000 and
      $1,500 from three employers, enter $2,000, not $5,500.
    - Who is one employer: a business with several places of work in the state
      is one (§ 41-27-530). Adding up separate periods with the same employer
      is the model's reading. It can be the employer from before that year
      began: the statute does not ask for a new one. Whether a business that
      changed hands, related companies or several federal agencies are one
      employer is not settled; the model counts whatever is entered.
    - Which earlier year: the latest one in which South Carolina paid benefits,
      however long ago, even if only for one partial week and whether or not
      the benefits ran out. That includes benefits based on federal civilian or
      military work (S.C. Code Regs. (Reg.) 47-35(B)) and a combined-wage claim
      that South Carolina paid (20 C.F.R. § 616.8(a)). If the most recent year
      paid nothing but an older one did, look past it: mark
      unemployment_insurance_received_in_prior_benefit_year true and describe
      the older one. That is the model's reading of "during which he received
      benefits"; we found no decision that settles it.
    - Leave out a year under another state's own law: "benefits" and "benefit
      year" here mean South Carolina's (§§ 41-27-160 and 41-27-170).
    - Not settled: a year whose benefits were later repaid. The model's choice
      is to count it, because § 41-41-40(A)(1) still calls someone who owes
      benefits back a person who "has received a sum as benefits".
    - Not settled either: a combined-wage claim that another state paid partly
      on South Carolina wages. Section 41-29-140(3) says that South Carolina's
      reimbursement to that state "is considered a benefit for the purpose of
      Section 41-35-50", which favors counting it. But § 41-35-50 also sets the
      maximum benefit amount, so those words may be about that alone, and
      § 41-27-160 gives such a claim the paying state's benefit year. The
      model's choice is to leave it out.
    - Prior weekly benefit amount: that year's full amount, before any
      reduction for earnings. If it was corrected, enter the corrected one,
      which "supersedes the original determination" (§ 41-35-640(B)). The new
      claim's amount plays no part. If you leave the prior
      amount at zero, the test uses the highest weekly maximum in force
      before this calendar year. Enter the actual amount if pay falls short, or
      if the claim began last year and
      unemployment_insurance_benefit_year_start_day is negative. Such a claim
      gets nothing without it, because the claim may have used up its benefits.
    - First day: count work from the day that year began. That is normally the
      Sunday of the week its claim was filed, earlier if the state backdated
      the claim for good cause, or the day after an older benefit year ended if
      the claim followed straight on from it (Reg. 47-21(E)).
    - Wages to count: gross pay for work done since then in jobs that South
      Carolina's unemployment insurance law covers. Include commissions,
      bonuses, the cash value of most noncash pay, tips reported to the
      employer in writing (§ 41-27-380(A)), and pay that is also part of the
      new base period. Count vacation and holiday pay earned by work since
      then: the agency's employer handbook (page 9) lists both as wages. Do not
      stop at the $14,000 taxable wage base, which is for employer tax only
      (§ 41-27-380(B)).
    - A job that never stopped counts, and so does part-time work while drawing
      benefits. The statute asks for insured work since that year began, not
      for a return to work.
    - Federal civilian work counts, whatever the new claim is based on: Reg.
      47-35(B) names pay "from a Federal agency", and § 41-29-140(1) counts
      federal wages if the agency agrees to reimburse the fund.
    - Military service that qualifies under 5 U.S.C. § 8521(a)(1) counts too.
      Enter the pay and allowances in the federal schedule that § 8521(a)(2)
      describes, not actual pay or basic pay alone. Use the pay grade at the
      latest discharge or release, and the schedule that applied when the first
      claim for the new benefit year was filed. That is federal law for a claim
      based on that service. Counting the service on any other claim, and at
      that amount, is the model's choice.
    - Work to leave out: self-employment, except by an owner of 25 percent or
      more of a business entity, whom § 41-27-265 covers unless the business
      has elected the owner out in writing; and work that
      § 41-27-260 excludes, such as work for one's own child or spouse, casual
      labor outside the employer's trade or business, and insurance or real
      estate sales paid only by commission.
    - Work covered only by another state's law: leave it out on an ordinary
      claim (§ 41-27-230(9)). On a combined-wage claim, not settled; the model
      counts whatever is entered.
    - Pay for work done before that year began, including severance or pay in
      lieu of notice from a job that ended before then: leave it out, even if
      it was paid later. That is the model's reading of "subsequent to".
    - Payments that § 41-27-380(A) says are not wages: employer-plan payments
      for retirement, for sickness or accident disability and its medical
      costs, or for death, the last only if the worker cannot take cash
      instead, assign the benefit or cash it in; drill pay of the South
      Carolina National Guard and the military reserves; the worker's share of
      Social Security tax, if the employer pays it, for farm work or household
      work in the employer's home; payments, other than vacation or sick pay,
      made after the month the worker turns 65 for a period in which the worker
      did not work for the employer; and noncash pay for farm or household
      work.
    - Not settled: severance, or pay in lieu of notice, from a job held since
      that year began, both of which the employer handbook (page 9) lists as
      wages; back pay for time not worked; and pay earned but not yet paid,
      because Reg. 47-25(B) treats "wages earned for employment" in a period as
      the wages paid in it. Section 41-27-380(A) counts back pay as wages if it
      is for a discharge and paid under a National Labor Relations Board order
      "or by private agreement, consent, or arbitration", but whether it is for
      insured work "performed" is not settled. The model counts whatever is
      entered.
    - Work after the new claim is filed counts. The statute sets no last day,
      and Reg. 47-35(B) pays the claim of someone held ineligible who
      "subsequently earns wages in employment" of eight times the amount. The
      model applies the test once, to the whole claim. If later work is what
      meets it, count in weeks_unemployed only the weeks after that, which is
      the model's choice. The model still takes off one unpaid waiting week.
      Whether a week before the test was met can serve as that week is not
      settled (§ 41-35-110(4)).
    - A claim that fails only this test still starts a benefit year, as the
      model reads §§ 41-27-160 and 41-35-390(3). Once later pay meets the test,
      keep describing that claim.
    - Wages an earlier claim used: leave them out of sc_ui_high_quarter_wages
      and sc_ui_base_period_wages (§ 41-27-150(C)). The model does not check.
      That limit is on "qualifying for a subsequent benefit year", so the model
      does not apply it to this test.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own. The model charges a new waiting week and gives a
    new maximum benefit amount in each one, whatever the claim has already
    used.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      describing the same earlier year, and do not mark the claim's own benefit
      year as an earlier one. If more pay has been earned since the entry was
      made, enter the largest total from one employer as it now stands.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false. So
      enter that input for all of them.
    - Leave sc_ui_high_quarter_wages and sc_ui_base_period_wages out for the new
      year, for everyone, or enter the same amounts for all. With the claim's
      start day entered as a negative number, the model keeps last year's.
      Without it they grow with incomes, as for a new claim.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and sc_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - For a different claim, enter that claim's own history. If the claim
      described before it paid benefits, that claim's benefit year is now the
      earlier one. If it paid nothing, keep describing the older year that
      paid. Enter every history input again, with false or zero for one that
      does not apply: each keeps the last value entered. Set the history inputs
      to false and zero only if South Carolina paid no benefits in any earlier
      year.

    Maximum weekly benefit amount. The law fixes it when the claim is filed
    (2022 Act No. 229, Section 1); the model uses the simulated year's, even
    for a claim that continues past January 1. So a claim that took effect
    before February 2, 2025, with high-quarter wages of $8,502 or more, gets up
    to $350 a week instead of $326 for its weeks in 2025 and January 2026. The
    test for a later benefit year uses the prior amount as entered, so this
    does not change it. The maximum is the DEW-published dollar amount; the
    model does not derive its statutory statewide-average-wage ceiling.

    Not modeled: alternate and extended base periods; combined-wage claims;
    seasonal worker adjustments (§ 41-31-52); non-monetary eligibility
    (including the less-than-full-time work condition); disqualifications;
    offsets (pensions, severance, workers' compensation and other deductions);
    Extended Benefits and training extensions; work sharing; and claim dates,
    balances carried from one calendar year to the next, or more than one claim
    in a year.

    Microsimulation limitation: the wage and claim-history inputs default to
    zero or false and are not imputed in the national dataset, so the program
    is inert in dataset runs and produces nonzero benefits only when the wage
    inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "South Carolina unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "sc_ui_monetarily_eligible"
    reference = (
        "https://www.scstatehouse.gov/code/t41c027.php",
        "https://www.scstatehouse.gov/code/t41c035.php",
        # Federal work and combined-wage reimbursements: § 41-29-140
        "https://www.scstatehouse.gov/code/t41c029.php",
        # Repaid benefits: § 41-41-40
        "https://www.scstatehouse.gov/code/t41c041.php",
        # S.C. Code Regs. 47-21(E), 47-25(B) and 47-35(B)
        "https://www.scstatehouse.gov/coderegs/Chapter%2047.pdf#page=12",
        "https://www.scstatehouse.gov/coderegs/Chapter%2047.pdf#page=14",
        "https://www.scstatehouse.gov/coderegs/Chapter%2047.pdf#page=20",
        # Claimant and employer handbooks
        "https://dew.sc.gov/sites/dew/files/Documents/ClaimantHandbook_Asof9.3.2025.pdf#page=25",
        "https://dew.sc.gov/sites/dew/files/Documents/Employer%20Handbook_As%20of%2010.2026.pdf#page=9",
        # The maximum weekly benefit amount is set when the claim is filed
        "https://www.scstatehouse.gov/sess124_2021-2022/bills/1090.htm",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sc.dew.unemployment_insurance
        weekly_payable = person("sc_ui_weekly_payable", period)
        maximum_benefit_amount = person("sc_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # § 41-35-110(4): the waiting week is unpaid. § 41-35-50 limits
        # total benefits in dollars (the MBA), not the number of weeks, so
        # partial-benefit weeks continue until the MBA is paid.
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
