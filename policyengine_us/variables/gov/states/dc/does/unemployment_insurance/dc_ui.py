from policyengine_us.model_api import *


class dc_ui(Variable):
    documentation = """
    Annual District of Columbia regular Unemployment Insurance benefit for one
    claim. The waiting week is unpaid and is deducted. D.C. waived it from
    March 11, 2020 to September 4, 2021, so the model, which reads the rule on
    January 1, deducts none in 2021. The statute caps total benefit dollars at
    26 times the weekly benefit amount rather than limiting the count of
    partially paid weeks.

    Later benefit years. "Wages received by an individual in the period
    intervening between the end of his last base period and the beginning of
    his last benefit year shall not be available for benefit purposes in a
    subsequent benefit year unless he has, subsequent to the commencement of
    such last benefit year, performed services for which he received wages for
    employment as defined in this subchapter, in an amount equal to at least 10
    times the weekly benefit amount for which he qualifies in such last benefit
    year" (D.C. Code § 51-107(c)(2)). So a claimant with an earlier benefit
    year who has since received ten times that year's weekly benefit amount for
    covered work keeps all the wages. One who falls short loses any that the
    section takes away, and the claim rests on the wages left.

    The model follows those words. D.C. may refuse some claims that the model
    pays on the wages left. The Department of Employment Services' booklet for
    claimants lists the ten times as a requirement for a second claim, and a
    2009 decision of the D.C. Court of Appeals (980 A.2d 1066) refused the
    whole claim of someone who had done no work since. What happens to a
    claimant with some covered pay, but less than ten times, is not settled.

    Enter the history in these inputs. The defaults describe a first claim.
    Where the inputs' own notes differ from these, follow these for D.C.
    - unemployment_insurance_has_prior_benefit_year: true for an earlier D.C.
      benefit year, even if it paid nothing.
    - unemployment_insurance_received_in_prior_benefit_year: also true if that
      year paid benefits for any week. Only then does the model ask for work
      since. Set it to true even if the benefits were later repaid, which is
      the model's choice.
    - unemployment_insurance_prior_weekly_benefit_amount: that year's full
      weekly benefit amount. Left at zero, the test uses the highest weekly
      maximum in force before the calendar year in which the new claim began,
      $444 for 2026. For a claim that began last year, enter its first day as a
      negative unemployment_insurance_benefit_year_start_day. Enter the actual
      amount if pay is less than ten times the maximum. Without it the claim
      rests on the wages left.
    - unemployment_insurance_insured_wages_since_prior_benefit_year: covered
      pay since that year began, as described below. Enter zero for a claimant
      who was paid in that year and has performed no services for pay since it
      began, even if vacation or other pay came in. D.C. does not use
      unemployment_insurance_wages_since_prior_benefit_year.

    What the model does with it:
    - A first claim, or a claimant who meets the test: the claim uses
      dc_ui_high_quarter_wages, dc_ui_base_period_wages and
      dc_ui_quarters_with_wages. The wages left are ignored.
    - A claimant who falls short: every wage test, the weekly benefit amount
      and so the maximum benefit use the wages left, from
      dc_ui_high_quarter_wages_after_removal,
      dc_ui_base_period_wages_after_removal and
      dc_ui_quarters_with_wages_after_removal. Left blank, they mean that
      nothing is left, and the model pays nothing. If the law takes nothing
      away, enter the same three figures again. If you enter the same total and
      leave either of the others blank, the model takes it from the full record.
    - Example, with 2026 amounts: the earlier weekly benefit amount was $444,
      so the test is $4,440. The claimant received $10,000 between the end of
      the earlier base period and the start of the earlier year, and since then
      $2,200 and $2,000 in two quarters for covered work. $4,200 falls short,
      so the $10,000 is lost. The $4,200 left gives $84 a week, up to $2,184.
    - A claimant who was paid in the earlier year and has no covered pay for
      work since: nothing is payable, whichever wages the claim rests on.
    - Only the wages left have to meet the wage tests, not the full record. A
      claimant who meets the ten times does not fall back on the wages left.
      With one very large early quarter, that claimant can miss the 1.5-times
      test and get less than one who falls just short. The law does not settle
      this.
    - D.C. can use the last four completed quarters, the alternative base
      period, for someone who does not qualify on the ordinary one. The model
      has none, so it can refuse or underpay a claimant whom that would help.

    Wages left. Start with the wages in the three base-period inputs:
    - Take out pay received from the day after the earlier claim's base period
      ended to the Saturday before the earlier benefit year began, whichever
      employer paid it. Go by payday, not by when the work was done.
    - Keep pay received later, even for work done before the earlier year.
      dc_ui_base_period_wages has a note on severance and similar pay.
    - Then enter the highest quarter, the total and the number of quarters that
      still hold wages. The highest quarter may be a different one.
    - The earlier year began on the Sunday of the week for which that claim was
      filed. Its base period was the first four of the last five calendar
      quarters completed before that Sunday (§ 51-101(6) and (8)).
    - Example: a claim filed Monday, February 3, 2025 has a year that began
      February 2 and a base period that ended September 30, 2024. Take out pay
      received from October 1, 2024 to February 1, 2025.
    - The total left always counts as entered. The number of quarters left can stay
      blank if the total and the highest quarter left are entered. The highest
      quarter left can stay blank if nothing was lost, or if it gives the maximum
      weekly benefit amount even after losing all that was lost. With both blank and
      wages lost, the other entries must also show that two quarters are left. They
      do if the total left is more than the full record's highest quarter. The law
      takes pay out of two quarters at most, so they also do if the full record has
      four quarters, or if it has three and the total left is less than its highest
      one. Otherwise the model refuses the claim. To be safe, enter all three.
    - If the new year begins six or more calendar quarters after the quarter in
      which the earlier year began, the new base period holds no such pay. In
      the example, that is a new year from July 2026 on.
    - If the earlier claim used the alternative base period, take out pay
      received from the first day of the quarter in which the earlier year
      began. Also leave the wages of that base period out of all six wage
      inputs, whatever was earned since: they "are not available for reuse in
      qualifying for any subsequent benefit years" (§ 51-101(6)(B)). The law
      does not say whether "in qualifying for" also keeps them out of the
      weekly benefit amount. Leaving them out of both is the model's choice.
      Whether the sentence also covers claims on the ordinary base period is
      not settled. It makes no difference to claims filed in 2026 or 2027,
      because no two such base periods overlap.

    Which earlier year, and which weekly benefit amount:
    - The year is the claimant's most recent D.C. one before this claim. A
      combined-wage claim that D.C. paid counts. Whether another state's year
      counts is not settled. Leaving it out is the model's choice.
    - A claim sets up a benefit year if its wages meet the wage tests, on the
      wages left or on all of them (§ 51-101(8)), even if dc_ui is zero.
      One that misses them sets up none, so do not mark it. For a claim refused
      only for want of work since a paid year, this is not settled. The model's
      choice is not to mark it, unless D.C. did start a benefit year on it.
    - The amount is the full weekly benefit amount, after any $1 or $2 cut for
      a small shortfall in wages and before deductions for earnings or a
      pension. If that claim was itself paid on the wages left, it is the
      amount that those wages gave. If it was corrected, enter the last one in
      effect, which is the model's choice.

    Pay since the earlier year began, for the ten times:
    - Both must be true: the work was done on or after the Sunday that began
      the earlier year, and the pay was received by the day the new claim was
      filed. The law gives no last day. Stopping at the new filing is the
      model's choice, and the booklet stops there too.
    - The model assumes that a claimant who gets nothing can file again after
      earning enough. Then describe that later claim. It does not give the lost
      wages back if more is earned after the filing.
    - Count gross pay for covered work: commissions, bonuses, noncash pay,
      customers' tips (§ 51-101(3)), part-time pay while drawing benefits, and
      wages that are also in the new base period. Count pay above the yearly
      taxable wage limit, which the model reads as a limit on employers'
      contributions only (§ 51-103).
    - Also count pay for vacation or sick leave taken in a job held since,
      which 7 DCMR 321.8 has employers report as wages, if the claimant has
      done some covered work since. That is the model's reading. Self-employment
      and work covered only by another state's law are not enough. Vacation pay
      alone does not show work: see "Work
      since an earlier year that paid benefits" below.
    - Count pay from a job that never stopped. The law asks for services since
      the year began, not for a new job. The 2009 decision speaks of "new
      covered employment", but no such job was at issue there, so this is the
      model's reading.
    - Leave out pay for work done before that Sunday, whenever it was received,
      and pay not yet received. If one payment covers work before and after
      that Sunday, count only the part for the later work. The wages left go
      by the payday alone.
    - Severance or pay in place of notice from a job lost before the earlier
      year is pay for earlier work, so leave it out (980 A.2d 1066, on
      severance).
    - Not settled: severance or pay in place of notice from a later job, and
      back pay for weeks not worked. For a claimant who has worked since, the
      model counts whatever is entered.
    - Not wages under § 51-101(3): payments under an employer's plan for its
      workers, or a class of them, for retirement, for sickness or accident
      disability and its medical costs, or for death, if the worker can neither
      take cash in place of the death benefit nor assign it or cash it in; and
      the worker's Social Security tax, if the employer pays it without
      deducting it. Under 7 DCMR 321.10: allowances for the employer's
      expenses, laundry of a required uniform, discounts on the employer's
      goods, and supper money.
    - Not covered work: self-employment; work covered only by another state's
      law; and work that § 51-101(2) leaves out, such as work for a church, a
      foreign government or a designated international organization, for one's
      son, daughter or spouse, or under 21 for a parent, casual labor outside
      the employer's business, insurance sales paid only by commission, and
      household work for an employer who did not pay $500 or more in cash in
      any calendar quarter. The section has more items, and exceptions.
    - Federal civilian and military work: leave it out on an ordinary claim
      (§ 51-101(2)(E)). On a claim based on federal service, count the service
      assigned to D.C. That is how the model reads 5 U.S.C. §§ 8502(b) and
      8521(b); it is not settled. A claimant who took a federal job only after
      the new base period ended has no such claim, so that pay does not count.
      For military service, enter the pay and allowances in the federal
      schedule that § 8521(a)(2) describes, not actual pay or basic pay alone.
      Use the pay grade at the latest discharge or release, and the schedule
      that applied when the first claim for the new benefit year was filed.
    - Combined-wage claims: whether later pay covered only by another state
      counts is not settled. The model counts whatever is entered.

    Work since an earlier year that paid benefits:
    - The model asks a claimant marked in
      unemployment_insurance_received_in_prior_benefit_year for a cent or more
      of covered pay for work since that year began. A claimant whose earlier
      year paid nothing is not asked, and neither is a first claim.
    - This is the model's choice. D.C.'s statute does not state it. Federal law
      approves a state's law only if "an individual who has received
      compensation during his benefit year is required to have had work since
      the beginning of such year in order to qualify for compensation in his
      next benefit year" (26 U.S.C. § 3304(a)(7)). That tells the state what
      its law must ask; it does not itself refuse a claimant. In 980 A.2d 1066
      the claimant had been paid, had done no work since, and was refused.
    - Work here means services performed for pay. Pay can count as wages in the
      base period and still not show work. The model has one input for the ten
      times and for this condition. So if a claimant who was paid in the
      earlier year has performed no services for pay since it began, enter zero
      in unemployment_insurance_insured_wages_since_prior_benefit_year, even if
      vacation pay, sick pay, severance, back pay or a late commission came in.
      The model then pays nothing, which is its choice. It also shows the ten
      times as missed. Pay of those kinds that
      counts as wages still goes in the base-period inputs, by payday.
    - A cent is enough only because no D.C. source gives another amount below
      the ten times. The court's reasoning speaks of the ten times, so it does
      not support paying a claimant with less.
    - Only covered pay is read, because that is the work D.C.'s law names.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own. The model charges a new waiting week and gives a
    new maximum benefit in each one, whatever the claim has already used.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      the history as it was for the old year, and do not mark the claim's own
      benefit year as an earlier one.
    - Leave the wage inputs out for the new year, or enter the same amounts for
      everyone. Enter the day the benefit year began as a negative number. The
      model then keeps last year's amount of each input that has no entry for
      the new year: dc_ui_high_quarter_wages, dc_ui_base_period_wages and the
      two of the same names that add "_after_removal". The two counts of
      quarters keep the last number entered. Without that day the amounts grow
      with incomes, as for a new claim. That does not change whether the ten times is
      met, but it can change the wage tests with limits in dollars and the weekly
      benefit amount. If the total is less than 1.5 times the highest quarter, the
      difference grows too and can pass $35 or $70. That can cost $1 a week, or at
      the $70 the whole claim.
      dc_ui_second_high_quarter_wages always grows, but no formula reads it.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and dc_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false. So
      enter that input for all of them.
    - For a different claim, enter that claim's own history. If the claim
      described before it set up a benefit year, that year is now the earlier
      one, even if it paid nothing. If it did not, keep the history from before
      it and add the covered pay received since. Work out and enter all six
      wage inputs again. Enter every history input again, with false or zero
      for one that does not apply: each keeps the last value entered. Set the
      history inputs to false and zero only if no D.C. benefit year came
      before.
    - The maximum weekly benefit amount applies by the date of the claim. The
      model uses the January 1 amount all year. The two are the same while the
      maximum stays at $444, as it has since January 5, 2020.

    Not modeled: the alternative and extended base periods; non-monetary
    eligibility; disqualifications; pension, severance, workers' compensation,
    and other offsets; Extended Benefits and training extensions; work sharing;
    expired dependent allowances; weeks or benefits already used before January
    1; and within-year changes in weekly earnings.

    Microsimulation limitation: wage, quarter, weekly-earnings and
    claim-history inputs default to zero or false and are not imputed, so this
    program is inert in dataset runs unless the inputs are supplied. A dataset
    can impute weeks_unemployed, but weeks without wages pay nothing.
    """

    value_type = float
    entity = Person
    label = "District of Columbia Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "dc_ui_monetarily_eligible"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-107",
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-109",
        # Employment, wages, base period and benefit year
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-101",
        # The yearly taxable wage limit
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-103",
        # 7 DCMR 321, what employers report as wages
        "https://dcregs.dc.gov/Common/DCMR/RuleList.aspx?ChapterNum=7-3",
        # Claimant's Rights and Responsibilities, file dated January 3, 2020 and
        # revised May 2019
        "https://does.dc.gov/sites/default/files/dc/sites/does/publication/attachments/01_03_20_UI%20Claimant%27s%20Rights%20and%20Responsibilities.pdf#page=4",
        # 980 A.2d 1066 (D.C. 2009), No. 07-AA-156
        "https://caselaw.findlaw.com/court/dc-court-of-appeals/1263185.html",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://www.law.cornell.edu/uscode/text/26/3304",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.does.unemployment_insurance
        weekly_payable = person("dc_ui_weekly_payable", period)
        weeks_paid = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        maximum_benefit = person("dc_ui_maximum_benefit_amount", period)
        return min_(weekly_payable * weeks_paid, maximum_benefit)
