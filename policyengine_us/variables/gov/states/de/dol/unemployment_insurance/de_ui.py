from policyengine_us.model_api import *


class de_ui(Variable):
    documentation = """
    Annual Delaware regular Unemployment Insurance benefit for one claim. It
    covers monetary eligibility (19 Del. C. § 3315(6)), the weekly benefit
    amount (§ 3313(t)), its reduction for low base-period wages (§ 3315(6)a.),
    the partial weekly benefit (§§ 3313(m) and 3302(26)), the maximum benefit
    (§ 3313(o)) and the one-week waiting period of 2014 to 2016 (79 Del. Laws
    c. 173), which no longer applies. Delaware has no dependent allowance.

    § 3313(o) caps the dollars paid in a benefit year, not the weeks. A
    claimant drawing reduced partial benefits keeps receiving them until the
    maximum benefit is used up or the benefit year ends. So the annual benefit
    is the weekly payable amount times the weeks claimed, less any waiting
    week, up to the maximum benefit, with no separate cap on weeks.

    Base period. The wage inputs describe the base period that applies to the
    claim (§ 3302(3)): the regular one, the first four of the last five completed
    quarters, or the alternate one, the four latest completed quarters, for a
    claimant whose wages in the regular one are too low. The tests and the
    amounts are the same for both. The model does not choose between them or
    check the choice. de_ui_base_period_wages says how to tell which applies.

    Later benefit years. "Wages paid to an individual prior to the date on
    which the individual filed a valid claim for benefits, but not paid until
    after the base period for such claim, may be considered as wages in a
    subsequent base period, relating to a new benefit year, only if subsequent
    to the date on which the individual filed such earlier valid claim such
    individual had become newly employed and had been paid wages in such new
    employment equal to not less than 10 times the individual's new weekly
    benefit amount" (§ 3315(6)b.). So a claimant with an earlier benefit year
    who has been paid 10 times the amount in new work keeps all the wages. One
    who falls short loses any of them that were paid from the day after the
    earlier base period ended to the day before the earlier claim was filed.
    The claim then rests on the wages left, which can be all of them.

    The Division of Unemployment Insurance's claimant handbook and FAQs
    describe the 10 times as a condition for any benefits in a second benefit
    year. The handbook adds that it "should not be considered to have the force
    of law". The model follows the statute's words, which take away wages and
    not the claim.

    A second rule covers a claimant whose earlier year paid benefits. The model
    asks for pay from some work since that year began, because federal law
    requires the state's law to ask for it. "Work since an earlier year that
    paid benefits", below, explains.

    Enter the history in unemployment_insurance_has_prior_benefit_year and
    unemployment_insurance_insured_wages_since_prior_benefit_year. If the
    earlier year paid benefits for any week, also set
    unemployment_insurance_received_in_prior_benefit_year to true. Without it
    the model does not ask for work since. Set it to true even if the benefits
    were later repaid, which is the model's choice. For a year that paid, also
    enter pay for all work since it began, insured or not, in
    unemployment_insurance_wages_since_prior_benefit_year. The defaults
    describe a first claim. Where those inputs' own notes differ from these,
    follow these for Delaware. Delaware does not use
    unemployment_insurance_prior_weekly_benefit_amount.

    What the model does with it:
    - A first claim, or a claimant who meets the test: the claim uses
      de_ui_high_quarter_wages, de_ui_second_high_quarter_wages and
      de_ui_base_period_wages. The wages left are ignored.
    - A claimant who falls short: the weekly benefit amount, the $720 and
      36-times tests and the maximum benefit use the wages left, from
      de_ui_high_quarter_wages_after_removal,
      de_ui_second_high_quarter_wages_after_removal and
      de_ui_base_period_wages_after_removal. The wages left are not put to the
      10-times test again.
    - Example, with 2026 amounts: a claim filed February 5, 2025 on the regular
      base period, and a new one filed February 10, 2026. The claimant was paid
      $13,000 in October to December 2024, $5,000 from January 1 to February 4,
      2025, a last paycheck of $1,000 on February 7, 2025, and $4,000 from a
      new job in July to September 2025. With all wages in, the weekly benefit
      amount is $19,000 / 46, or $413, and $4,000 is below 10 x $413 = $4,130.
      The $18,000 paid before February 5, 2025 is lost. The $5,000 left gives
      $108 a week, up to $2,500 in all.
    - A claimant who was paid in the earlier year and has no pay for work since
      it began: nothing is payable, whichever wages the claim rests on.
    - If a claimant falls short and the wages left are blank, the model takes
      it that none are left and pays nothing. If the law takes nothing away,
      enter the same three figures again. If you enter the same total and leave
      any of the others blank, the model takes those from the full record.

    Wages left. Start with the wages in the three base-period inputs, and go by
    payday, not by when the work was done:
    - Take out all wages paid from the day after the earlier claim's base
      period ended to the day before that claim was filed, whoever paid them.
      That includes late pay for work done in the earlier base period.
    - Keep wages paid on the day the earlier claim was filed or later, such as
      a last paycheck, severance or back pay from the old job. Add nothing paid
      after the new base period.
    - Then enter the highest quarter, the second-highest and the total of what
      is left. The highest quarter may be a different one.
    - Both base periods are counted back from the Sunday that began the benefit
      year (§ 3302(3) and (5); 19 DE Admin. Code 1202 § 6.1.1), but the wages
      are lost up to the day before the filing itself. In the example, the
      earlier year began February 2, 2025. Its regular base period was October
      2023 to September 2024, so pay from October 1, 2024 to February 4, 2025
      is lost.
    - The model compares the wages left with all the wages, to catch typing
      errors. A pair that passes can still be wrong for your dates.
      de_ui_monetarily_eligible lists the checks.
    - An amount above $131,072 is not stored to the cent. It can be a cent off
      just above that and about 6 cents off at $2 million. So a total left that
      is a few cents short can count as the full total, and a figure left blank
      then comes from the full record. If every figure is entered, no benefit
      turns on it, because so much pay is far past every limit in the law: at most
      $4,500 for the 10-times test, $20,700 in two quarters for the highest
      weekly benefit amount and $23,400 in all for the highest maximum benefit.
      The check for typing errors allows for the difference.
    - Which base period the new claim uses: put the regular one to the 10-times
      test first. That shows which of its wages count: all of them if the claimant
      meets the test, and otherwise the wages left. If those are $720 or more,
      the regular one applies. If they are less, whether the test was met or not,
      describe the alternate one in all six wage inputs. It gets its own 10-times
      test, with the weekly benefit amount from all its wages, and the same pay is
      lost if the claimant falls short there.
    - If the regular base period held too few wages, the earlier claim rested
      on the four latest completed quarters instead (§ 3302(3)). That base
      period ended with the last quarter completed before its year began, so
      less is lost: in the example, only pay from January 1 to February 4,
      2025. The pay of October to December 2024 then stays, though the earlier
      claim used it too. We found no rule that takes it out.
    - The dates matter near the end of a quarter. A claim filed Friday, January
      2, 2026 has a year that began December 28, 2025 and a regular base period
      that ended June 30, 2025, so pay from July 1, 2025 to January 1, 2026 is
      lost. If that claim rested on the alternate one, which ended September 30,
      2025, only pay from October 1, 2025 to January 1, 2026 is lost.
    - A new claim whose year begins six or more quarters after the quarter of
      the earlier filing has none of these wages in its base period, so nothing
      is taken away.

    Which earlier year, and which weekly benefit amount:
    - The earlier year is the latest one set up under Delaware law before this
      claim, a combined-wage claim that Delaware paid included (20 C.F.R.
      § 616.8(a)). Count it even if it paid nothing, because the law asks about
      a valid claim, not about payment.
    - A claim is valid if it was made as § 3317 requires and its wages meet
      § 3315(6)a. (§ 3302(5), which still cites the paragraph's old number). So
      a properly filed claim sets up a benefit year if
      de_ui_monetarily_eligible is true, on the wages left or on all of them,
      even if de_ui is zero. Do not mark an application refused for too few
      wages.
    - A claimant refused only because no work was done since a paid year may
      still have a valid claim, and so a new benefit year. The law does not
      settle this. The model pays nothing. For a later claim, do not mark the
      refused one as an earlier year: keep the history from before it, and add
      the pay since. If the state did start a benefit year on the refused
      claim, mark that year instead, and mark it as paid only if it paid
      benefits. Both are the model's choice.
    - Leave out a year under another state's law, which is not a claim under
      Delaware's § 3317, and a claim that was canceled before any week was
      claimed. The law settles neither outright, so both are the model's
      choice.
    - The test uses the new claim's weekly benefit amount with all wages in,
      after the minimum and maximum and before the deduction for earnings. For
      a claimant who falls short, the payment uses the amount without the lost
      wages. The law does not say whether the "new weekly benefit amount" is
      the one before or after the wages are taken out, so this is the model's
      choice. The FAQs speak of the amount "for which you would be eligible
      during the new benefit year". Taking the wages out first would lower the
      test, in the example to 10 x $108 = $1,080, and more claimants would
      pass.
    - If the state corrects the wages behind the amount, enter the corrected
      ones in all the base-period inputs. The law does not say whether that
      reopens the test, so using the corrected amount is the model's choice.

    Wages since the earlier claim, for the 10-times test:
    - Count wages paid from the day after the earlier claim was filed to the
      day the new one is filed, in covered jobs that began after that earlier
      filing. The pay need not be in the new base period. Pay received on the
      day of the earlier filing is neither lost nor counted. The handbook
      counts "since the beginning of your preceding benefit year", which can be
      six days before that filing. The model follows the statute.
    - The law gives no last day. Stopping at the new filing is the model's
      choice, because "had become" and "had been paid" look back from the new
      claim.
    - The model assumes that a claimant whose wages miss the tests can file
      again after earning enough; then describe that later claim. We found no
      rule that sets a wait. The model does not give the lost wages back if
      more is paid later in a benefit year that has started.
    - "Newly employed": leave out a job that never stopped, even a part-time
      one, and any pay from the old job. Those wages still stay in the base
      period if they were paid on or after the filing day. The law asks for new
      employment, not a new employer, so the model counts a return to the old
      employer after the job had ended, but not a recall from a layoff that
      never ended it. It adds up several new jobs. The law settles none of
      these three, so they are the model's choice.
    - Covered work: § 3315(6)a. defines wages for the whole of paragraph (6) as
      "wages for employment by employers", so the model counts only covered
      work. § 3315(6)b. does not repeat the point. The same definition counts
      an employer's wages only if it became a covered employer before the new
      benefit year began.
    - Kinds of pay to count from a new job: gross pay, part-time work included,
      tips, commissions, bonuses, noncash pay, holiday pay, back pay awards and
      severance (§ 3302(27)), and pay above the yearly taxable limit, which
      § 3302(28)(A) leaves out only for the employer's taxes.
    - Work to leave out: self-employment and what § 3302(14) and (15) do not
      cover, on their terms. Examples are work for a church, for one's child or
      spouse, or under 18 for a parent; work by students for their school;
      insurance or real estate sales paid only by commission; and household
      work for an employer that pays under $1,000 in a quarter.
    - Payments that § 3302(28)(B) to (F) says are not wages, on its terms:
      those under an employer's plan for retirement, for sickness or accident
      disability and its medical costs, or for death, the last only if the
      worker can't choose cash instead, assign the benefit or cash it in; the
      worker's Social Security tax, if the employer pays it without deducting
      it;
      vacation pay and attendance bonuses "paid during or incident to any
      period of unemployment"; and pay that chapter 19 requires of an employer
      that did not give notice of a mass layoff, closing or relocation. They
      stay out of the base-period inputs and the wages left too.
    - Work in another state: leave out work covered only by that state's law.
      Whether later pay from another state counts on a combined-wage claim is
      not settled, and the model counts whatever is entered.
    - Federal civilian and military work: leave it out on an ordinary claim,
      which is how the model reads § 3302(15)(F). On a claim based on federal
      service, count the service assigned to Delaware (5 U.S.C. §§ 8502(b) and
      8521(b)). For military service, enter the pay and allowances in the
      federal schedule that § 8521(a)(2) describes, not actual pay or basic pay
      alone. Use the pay grade at the latest discharge or release, and the
      schedule that applied when the first claim for the new benefit year was
      filed. Whether active duty that began after the earlier filing is new
      employment is not settled.

    Work since an earlier year that paid benefits:
    - Who is asked: only a claimant marked in
      unemployment_insurance_received_in_prior_benefit_year. One whose earlier
      year paid nothing is not asked, and neither is a first claim. The amount
      asked for is a cent or more.
    - Why: federal law approves a state's law only if, among other things, "an
      individual who has received compensation during his benefit year is
      required to have had work since the beginning of such year in order to
      qualify for compensation in his next benefit year" (26 U.S.C.
      § 3304(a)(7)). That tells the state what its law must ask; it does not
      itself refuse a claimant. The U.S. Department of Labor says that the
      claimant "must perform services for remuneration after the beginning of
      the first benefit year" (Unemployment Insurance Program Letter 18-92). We
      found no section of Delaware's law that states the rule for a claimant
      whose claim does not need the lost wages. So asking for the work is the
      model's choice, and so is the amount.
    - What to enter: put pay for all work done from the Sunday that began the
      earlier benefit year to the day the new claim is filed in
      unemployment_insurance_wages_since_prior_benefit_year. Include covered
      work, a part-time job that never stopped, work that is not covered and
      genuine self-employment. Leave out volunteer work. The model reads the
      larger of this and the insured wages. So a claimant whose only work since
      is an old part-time job enters zero in the insured wages and that job's
      pay here.
    - What is not work: the Department says that pay received since the year
      began for work done before it does not count, and neither do back pay,
      vacation pay, separation pay and disability pay. Leave them out of this
      input. If a claimant who was paid in the earlier year has only such pay
      since, enter zero in both inputs for pay since that year. The model then
      pays nothing. Severance from the old job still goes in the base-period
      inputs and the wages left, so the weekly benefit amounts worked out
      before eligibility still include it.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own and gives a new maximum benefit, whatever the
    claim has already used, so running such a claim year by year can pay more
    than § 3313(o) allows. In 2014 to 2016 each year also charges a waiting
    week.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      the history inputs as they were for the old year, and do not mark the
      claim's own benefit year as an earlier one.
    - Enter all six wage inputs again for the new year:
      de_ui_high_quarter_wages, de_ui_second_high_quarter_wages,
      de_ui_base_period_wages and the three whose names add "_after_removal".
      They grow with incomes when carried over, which can raise the weekly
      benefit amount and with it the 10-times test. A claimant who met the test
      can then fall short, and is paid only on the wages left, or nothing if
      those are blank. If only some are entered again, the six can stop fitting
      together. For example, the wages left can grow past the full ones, and
      the model then refuses a claimant who falls short. That does not touch
      one who meets the test, whose claim does not use the wages left.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and de_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false. So
      enter that input for all of them, the wages left included.
    - For a different claim, enter that claim's own history. If the claim
      described before it set up a benefit year, that year is now the earlier
      one, even if it paid nothing. If it did not, keep the history from before
      it and add the pay since. Work out all six wage inputs again, because the
      new claim has a new base period. Enter every history input again, with
      false or zero for one that does not apply: each keeps the last value
      entered. Set the history inputs to false and zero only if no Delaware
      benefit year came before.

    Maximum weekly benefit amount. The law fixes it by when the benefit year
    begins: $330 from January 1, 2004, $400 from June 30, 2019 and $450 from
    April 2, 2023, unchanged since. The model uses the one in force on the day
    in unemployment_insurance_benefit_year_start_day, for the whole benefit year.
    - If the benefit year began in the year modeled, count January 1 as day 1.
      April 2, 2023 is day 92.
    - If it began the year before, count back from January 1 and enter a
      negative number. For 2024, March 26, 2023 is -281. The day does not carry
      over, so enter it again for each year.
    - If no day is entered, the model uses the maximum of December 31, which
      covered most of the year in both: $400 for 2019 and $450 for 2023. For a
      benefit year that began before the change, that can pay too much. It also
      makes the 10-times test too high: at the maximum, new-job wages of
      $4,000.00 to $4,499.99 in a 2023 run, or $3,300.00 to $3,999.99 in a 2019
      run, wrongly fall short. The same goes for a claim that runs on into 2020
      or 2024. In all other years the day changes nothing.
    No other amount has changed during a year since the model's start in 2004.

    weeks_unemployed counts only weeks of unemployment as § 3302(26) defines
    them: a week in which the claimant "performs no services and with respect
    to which no wages are payable", or a "week of less than full-time work" in
    which wages payable are less than the weekly benefit amount plus the
    greater of $10 or 50% of it.
    - A full-time week belongs in neither weeks_unemployed nor
      de_ui_gross_weekly_earnings, which describes the wages of a typical
      claimed week. The model uses the same earnings for every week claimed.
    - Count every other qualifying week. That includes a week after a layoff
      from a full-time job in which the claimant goes on working unchanged
      hours at a separate part-time job (the Department's employer FAQs). Enter
      that job's weekly wages in de_ui_gross_weekly_earnings.
    - A cut in established part-time hours can also qualify. In C.A. No.
      S10A-05-003 (Del. Super. Ct. 2011) a part-time worker with his own small
      company was refused because he had done some work. The court reversed,
      because the full definition covers weeks of fewer hours than normal.
    - Changing hours in an as-needed job do not qualify by themselves. For the
      partial claims of workers still attached to an employer, 19 DE Admin.
      Code 1202 § 22.1 defines a "partially unemployed individual" as one
      "still employed by his or her employer but worked less than his or her
      regular full-time hours because of the lack of full-time work". In C.A.
      No. N23A-02-001 (Del. Super. Ct. 2023) a part-time worker paid by
      commission, with no guaranteed hours, was refused partial benefits. The
      court affirmed, because without regular full-time hours she could not
      work less than them.

    Not modeled:
    - The choice between the regular and the alternate base period.
    - Non-monetary eligibility under § 3315(1) to (4), such as registration,
      weekly claims, being able and available to work and seeking it, and
      reemployment services; disqualifications (§ 3314); limits on seasonal
      work (§ 3316); and school employees between terms (§ 3315(7)).
    - Offsets for pensions, annuities, disability pay and workers'
      compensation (§ 3313(p)), and for severance; and money withheld for child
      support and food stamps (§ 3313(q) and (r)). Severance still counts as
      wages in the base period.
    - Extended Benefits and other extra weeks in times of high unemployment,
      training extensions, work sharing and the COVID-era waivers.
    - Special coverage rules, such as for crews of American vessels
      (§ 3302(14)(F)); interstate claims, and how a combined-wage claim is put
      together.
    - Benefit-year timing: the extension of a benefit year by up to six days
      (§ 3302(5)), the seven-day week of 19 DE Admin. Code 1202 § 10.1.2,
      amounts fixed when a benefit year begins, and weeks or benefits already
      used before January 1.

    Microsimulation limitation: wage, weekly-earnings and claim-history inputs
    default to 0 or false and are not imputed, so this program is inert in
    dataset runs unless calculator users supply those inputs. A dataset can
    impute weeks_unemployed, but weeks without wages pay nothing.
    """

    value_type = float
    entity = Person
    label = "Delaware unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "de_ui_monetarily_eligible"
    reference = (
        # 19 Del. C. §§ 3313(m), (o), (t), 3315(5), (6)
        "https://delcode.delaware.gov/title19/c033/sc02/index.html",
        # 19 Del. C. § 3302, base period, benefit year, unemployment, wages, employment
        "https://delcode.delaware.gov/title19/c033/sc01/index.html",
        "https://legis.delaware.gov/SessionLaws/Chapter?id=16195",
        # 53 Del. Laws c. 158, § 5, the origin of § 3315(6)b.
        "https://legis.delaware.gov/SessionLaws/Chapter?id=30134",
        "https://labor.delaware.gov/divisions/unemployment-insurance/claimant-faqs/",
        "https://laborfiles.delaware.gov/main/dui/handbook/UI%20Claimant%20Handbook.pdf#page=17",
        # 19 DE Admin. Code 1202 § 2.0, § 6.1.1 (PDF page 2) and § 22.1 (page 10)
        "https://regulations.delaware.gov/api/AdminCode/title19/1202/d27f654d-b58c-4057-95cc-ff7e8c264e59#page=1",
        "https://regulations.delaware.gov/api/AdminCode/title19/1202/d27f654d-b58c-4057-95cc-ff7e8c264e59#page=10",
        # Partial benefits after a full-time layoff with a continuing part-time job
        "https://labor.delaware.gov/divisions/unemployment-insurance/employer-faqs/",
        # Del. Super. Ct., C.A. No. S10A-05-003 (2011), reduced hours
        "https://courts.delaware.gov/opinions/download.aspx?ID=157380#page=4",
        # Del. Super. Ct., C.A. No. N23A-02-001 (2023), as-needed hours
        "https://courts.delaware.gov/Opinions/Download.aspx?id=348980#page=7",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://www.law.cornell.edu/uscode/text/26/3304",
        # U.S. Department of Labor: Unemployment Insurance Program Letter 18-92, then
        # its page on work between two benefit years
        "https://www.dol.gov/sites/dolgov/files/ETA/advisories/UIPL/1992/uipl_1892.html",
        "https://oui.doleta.gov/unemploy/pdf/uilaws_doubledip.pdf",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.dol.unemployment_insurance
        weekly_payable = person("de_ui_weekly_payable", period)
        maximum_benefit_amount = person("de_ui_maximum_benefit_amount", period)
        weeks_unemployed = max_(person("weeks_unemployed", period), 0)
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
