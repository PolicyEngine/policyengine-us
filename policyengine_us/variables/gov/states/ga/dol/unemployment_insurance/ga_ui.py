from policyengine_us.model_api import *


class ga_ui(Variable):
    documentation = """
    Annual Georgia regular Unemployment Insurance payment for one claim. The
    first eligible week is payable.

    Later benefit years. "Between the filing of one benefit year claim and the
    filing of another benefit year claim, an individual must have performed
    services in bona fide employment and earned insured wages for such
    services. These wages for insured work must equal or exceed ten times the
    weekly benefit amount of the new claim in order to establish entitlement"
    (O.C.G.A. § 34-8-193(g)). A claimant who falls short gets no benefits,
    though failing this test does not change ga_ui_weekly_benefit_amount. Enter
    that history in unemployment_insurance_has_prior_benefit_year and
    unemployment_insurance_insured_wages_since_prior_benefit_year;
    unemployment_insurance_received_in_prior_benefit_year also marks an earlier
    year. The defaults describe a first claim. A claimant with an earlier year
    whose wages are left at zero gets no benefits. Where those inputs' own
    notes differ from these, follow these for Georgia.
    - Which earlier year: the latest one set up under Georgia's law before
      this claim. The model also counts a combined-wage claim that Georgia
      paid, because its benefit year is then Georgia's (§ 34-8-23(b) and 20
      C.F.R. § 616.8(a)), though no text settles that for this test. Count the
      year even if it paid nothing, because the law asks about filing, not
      payment. If the claimant just stopped claiming, or later repaid the
      benefits, still count it. The law does not say which year applies after
      several, so using the latest is the model's choice.
    - Which not to mark: an application that set up no benefit year, including
      one refused under this test, as explained below. That is how the
      model reads "benefit year claim". Leaving out a year under another
      state's law is the model's choice. Also not settled: a claim that the
      state later found not valid. The model follows what is marked.
    - Weekly benefit amount: the new claim's, which the model computes, after
      the $55 minimum and $365 maximum and before the deduction for earnings.
      Georgia does not use unemployment_insurance_prior_weekly_benefit_amount.
      If the state corrects the wages behind the new amount, enter the
      corrected ones in all the base-period inputs. The law does not say which
      amount then applies, so that is the model's choice.
    - Days to count: work from the day the earlier claim was filed to the day
      the new one was filed. The earlier benefit year can begin up to six days
      before its claim was filed, on the Sunday of that week (§ 34-8-23(a)(2)).
      Leave out work in those days.
    - A claim the employer filed: its benefit year begins "the Sunday preceding
      the first pay week ending date submitted" (the state's guide to these
      claims, page 4), and the employer files after that week ends. The law
      does not settle whether "filing" then means the day the claim was sent
      in. Using that day is the model's choice.
    - Wages to count: gross pay for work done between those days in insured
      work, which is "employment for a liable employer" (§ 34-8-41), even if
      not yet paid. Government employers, and employers that make payments in
      lieu of contributions, are liable too (§ 34-8-42). Include part-time work
      while drawing benefits, wages that are also in the new base period,
      commissions and bonuses (§ 34-8-49(a)(1)), tips that the federal
      unemployment tax covers (employer handbook, page 77), and holiday and
      vacation pay (Rule 300-2-3-.01(2)(a)). Do not stop at the taxable wage
      limit.
    - A part-time job that never stopped: count it. The law asks for services
      and wages between the two filings, not for a break in work.
    - Bona fide employment: the law does not define it. The model counts
      whatever is entered, so enter only pay from genuine jobs.
    - Severance, pay in lieu of notice, back pay for time not worked, and leave
      earned before the earlier claim was filed but paid out later: not
      settled. The law does not list severance among payments that are not
      wages, but this test counts only wages earned for services performed
      between the filings. Leaving all four out is the model's choice. A last
      paycheck, commission or bonus for work between the filings counts.
    - Wages to leave out: pay for work done before the earlier claim was filed,
      even if it was paid later; self-employment income, including pay to a
      contractor who meets the § 34-8-35(f) test, though being called a
      contractor is not enough to leave pay out; and work that § 34-8-35(j)
      and (n) leave out of employment, such as work for a church,
      a son, daughter or spouse, or a railroad; work under 21 for a parent;
      insurance or real estate sales paid only by commission; and ride or
      delivery work through an app, on the contract terms the section sets.
    - Payments that § 34-8-49(b) says are not wages. Payments under an
      employer's plan for its employees or a class of them: when a job ends
      because of death or retirement for disability, unless they would have
      been paid anyway; to supplement unemployment benefits; for sickness or
      accident disability, though those made to the worker or dependents are
      left out only if received under a workers' compensation law; for medical
      or hospital costs of sickness or accident disability; for death; and for
      temporary layoff, though those made to the worker or dependents are left
      out only if they come from a fully vested account in the worker's name
      under a qualified pension or profit-sharing plan. Also the worker's
      Social Security tax, if the employer pays it without deducting it, for
      farm work or work in the employer's home; pay for work by a noncitizen
      who was not then a lawful permanent resident, lawfully present to do that
      work, or otherwise permanently residing in the country under color of
      law; noncash pay for farm work or work outside the employer's trade or
      business; sick, accident or medical payments made more than six calendar
      months after the last month worked for that employer; payments to or from
      trusts, annuities, pensions and cafeteria plans as 26 U.S.C. § 3306(b)(5)
      defines them; and payments to a survivor or estate after the year of
      death. But § 34-8-49(c) counts other pay for services in Georgia to the
      extent that the federal unemployment tax applies to it.
    - Work in another state: count it if Georgia's law covers the job
      (§ 34-8-35(b), (d) and (e)). Leave out work covered only by another
      state's law. On a new combined-wage claim, whether that work counts is
      not settled, and the model counts whatever is entered.
    - Federal civilian and military work: leave it out on an ordinary claim
      (§ 34-8-35(n)(4)). On a claim based on federal service, count the service
      assigned to Georgia. That is how the model reads 5 U.S.C. §§ 8502(b) and
      8521(b). For military service, enter the pay and allowances in the
      federal schedule that § 8521(a)(2) describes, not actual pay or basic pay
      alone. Use the pay grade at the latest discharge or release, and the
      schedule that applied when the first claim for the new benefit year was
      filed. Reserve duty counts only if continuous for 180 days or more
      (§ 8521(a)(1)).
    - Work after the new claim is filed does not count toward it, because the
      law looks between the two filings. The model assumes that a claimant who
      falls short can file again after earning enough; then describe that
      later claim, and add the insured wages earned since to those already
      entered. We found no rule that sets a wait.
    - Whether a claim that fails this test still starts a benefit year is not
      settled. The model reads the law to say no: a benefit year needs a "valid
      claim" (§ 34-8-23), whose wages "establish a monetary entitlement as
      provided in Code Section 34-8-193" (§ 34-8-48), the section that holds
      this test. But § 34-8-48 speaks only of base-period wages.
    - Alternative base period, the last four completed quarters
      (§ 34-8-21(b)): not modeled. A claimant who fails this test might meet it
      there, if the weekly benefit amount is lower. Whether failing this test
      alone opens that base period is not settled.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own. The model charges no waiting week, but it gives a
    new maximum benefit in each one, whatever the claim has already used.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      the history as filed, and do not mark the claim's own benefit year as an
      earlier one.
    - Enter ga_ui_high_quarter_wages, ga_ui_second_high_quarter_wages and
      ga_ui_base_period_wages again for the new year. Unlike the claim history,
      they grow with incomes when carried over. That can raise the weekly
      benefit amount and with it this test, so a claimant who passed can fail.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and ga_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - For a different claim, enter that claim's own history. If the claim
      described before it set up a benefit year, that year is now the earlier
      one, even if it paid nothing. As the model reads the law, a claim
      refused under this test set up none, so keep the history from before it
      and add insured wages earned since. Enter every history input again,
      with false or zero for one that does not apply: each keeps the last
      value entered. Set the history inputs to false and zero only if no
      Georgia benefit year came before.
    - The law fixes the minimum and maximum weekly benefit amounts, and the
      unemployment rate that sets the number of weeks, by when a claim was
      filed or its benefit year began. The model uses the simulated year's.
      Neither amount has changed since July 1, 2019, and every rate in the
      model gives 14 weeks, so no result is wrong for this reason today.

    Not modeled: alternate and extended base periods, non-monetary eligibility,
    disqualifications, the wage credits that § 34-8-193(h) preserves for people
    who entered the armed services during a national emergency, pensions,
    severance and workers' compensation offsets, Extended Benefits, training
    extensions, work sharing, interstate and combined-wage claims, or varying
    weekly earnings and allocations across calendar years.

    Microsimulation limitation: the wage, quarter and claim-history inputs
    default to zero or false and are not imputed in the national dataset, so
    the program is inert in dataset runs. Calculations use supplied regular
    base-period wages and assume constant gross earnings across the claimed
    weeks.
    """

    value_type = float
    entity = Person
    label = "Georgia Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ga_ui_monetarily_eligible"
    reference = (
        # § 34-8-193, PDF pages 67-68, 70 and 71
        "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=67",
        "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=71",
        "https://dol.georgia.gov/document/unemployment-benefits/ui-claimant-handbook/download#page=18",
        # §§ 34-8-23 and 34-8-35
        "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=30",
        "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=31",
        # §§ 34-8-21, 34-8-41, 34-8-42, 34-8-48 and 34-8-49
        "https://codes.findlaw.com/ga/title-34-labor-and-industrial-relations/ga-code-sect-34-8-21/",
        "https://codes.findlaw.com/ga/title-34-labor-and-industrial-relations/ga-code-sect-34-8-41/",
        "https://codes.findlaw.com/ga/title-34-labor-and-industrial-relations/ga-code-sect-34-8-42/",
        "https://codes.findlaw.com/ga/title-34-labor-and-industrial-relations/ga-code-sect-34-8-48/",
        "https://codes.findlaw.com/ga/title-34-labor-and-industrial-relations/ga-code-sect-34-8-49/",
        # Rule 300-2-3-.01, the employer handbook and the employer-filed claims guide
        "https://rules.sos.ga.gov/GAC/300-2-3",
        "https://dol.georgia.gov/document/unemployment-tax/employer-handbook/download#page=77",
        "https://dol.georgia.gov/document/unemployment-benefits/employer-filed-claims-guide/download#page=4",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://www.law.cornell.edu/uscode/text/26/3306",
    )

    def formula_2026(person, period):
        weekly_payable = person("ga_ui_weekly_payable", period)
        max_benefit = person("ga_ui_maximum_benefit_amount", period)
        # The first eligible week is payable. The statutory cap applies to
        # benefit-year dollars, including when reduced payments span more weeks.
        weeks_paid = max_(person("weeks_unemployed", period), 0)
        return min_(weekly_payable * weeks_paid, max_benefit)
