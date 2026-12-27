from policyengine_us.model_api import *


class il_ui(Variable):
    documentation = """
    Annual Illinois regular unemployment insurance benefits for one claim.

    Section 403 caps the total benefits payable in a benefit year, not the
    number of weeks paid. The 26 (24 in 2029) full-benefit weeks only size
    that dollar maximum, so a claimant receiving reduced weekly payments
    keeps drawing them past that many paid weeks until the maximum benefit
    amount is exhausted or the benefit year ends.

    Later benefit years. "An individual shall be ineligible for benefits for
    any week in a benefit year which begins on or after January 1, 1972,
    unless, subsequent to the beginning of his immediately preceding benefit
    year with respect to which benefits were paid to him, he performed bona
    fide work and earned remuneration for such work equal to at least 3 times
    his current weekly benefit amount" (820 ILCS 405/607(B)). Enter that
    history in unemployment_insurance_received_in_prior_benefit_year and
    unemployment_insurance_wages_since_prior_benefit_year; insured wages
    entered in unemployment_insurance_insured_wages_since_prior_benefit_year
    count too. The defaults describe a first claim. A claimant marked as paid
    whose pay is left at zero gets no benefits. A claimant who falls short
    gets none either, but il_ui_weekly_benefit_amount stays positive, because
    the claim still starts a benefit year (§§ 242 and 409(C)(1)(c)). A new
    claim must normally wait until that year ends.
    - Which earlier year: the last one that paid benefits under Illinois's
      law, a combined-wage claim that Illinois paid included (20 C.F.R.
      § 616.8(a)). If the most recent year paid nothing but an older one did,
      look past it: mark unemployment_insurance_received_in_prior_benefit_year
      true and count pay from the start of the year that paid. That is how the
      model reads "with respect to which benefits were paid to him". The
      state's benefit handbook agrees ("your prior benefit year in which you
      were paid benefits"), though we found no decision on it. The state's
      guide to the Act names only "the immediately preceding benefit year";
      the model follows the statute. A year that paid nothing, or in which the
      claimant served only the unpaid waiting week, does not trigger the test.
      Because § 202 defines benefits as money payable under the Act, the model
      reads a year that paid only work-sharing benefits as counting, and
      another state's year as not counting. Not settled: a combined-wage claim
      that another state paid (§ 242), and a year whose benefits were later
      repaid.
    - Weekly benefit amount: the new claim's, which the model computes,
      without dependents' allowances, which § 401(I)(C) pays "in addition". The
      state can later correct the wages behind it (§ 703). Section 607 does
      not say which amount then applies. Using the corrected one is the
      model's choice, so enter the corrected wages in all three base-period
      inputs. Illinois does not use
      unemployment_insurance_prior_weekly_benefit_amount.
    - Pay to count: gross pay for genuine work done since that year began, in
      any state, whether or not unemployment insurance covers the job. The
      statute says "earned", so include pay that is not yet paid. Include
      part-time pay earned while drawing benefits, federal pay, and
      commissions and bonuses for that work. Pay as an election judge or for
      voluntary jury service counts (56 Ill. Adm. Code 2920.66 and
      2920.69(b)). The model also counts tips reported to the employer, which
      § 234 treats as wages. That year normally began on the Sunday of the
      week its claim was filed (§ 242 and 56 Ill. Adm. Code 2720.105). A claim
      filed before the claimant was out of work began with the next week of
      unemployment, and a late claim can be backdated for good cause.
    - Bona fide work: a decision in the state's digest of precedents
      (84-BRD-295) concerned cash that a claimant said friends had paid him
      for repairing their cars. It said that bona fide work "does not
      necessarily require an employer-employee relationship" but means "work
      performed in good faith, not merely to requalify for unemployment
      benefits", and did not count the repairs, because it found they were done
      solely to requalify. So leave out work done only to requalify. The model
      reads genuine self-employment as counting; whether to use net or gross
      income is not settled.
    - Pay to leave out: pay for work done before that year began, even if it
      was paid later, and mandatory jury pay (56 Ill. Adm. Code 2920.69(a)).
      As the model reads the statute, also leave out severance for past
      services, and payments that are not for work, such as pensions, strike
      benefits and unemployment benefits. A last paycheck for work done since
      that year began counts.
    - Payments that § 235 leaves out of "wages":
      (1) payments for death, or for medical or hospital costs of sickness or
      accident disability, under an employer's plan for its workers or a class
      of them;
      (2) payments under such a plan for the sickness or accident disability
      itself, but those made to the worker or a dependent are left out only if
      they are received under a workers' compensation law. Other sick or
      disability pay from the plan is "wages" unless (3) applies, because
      § 235 follows the federal rule in effect on January 1, 1985 (26 U.S.C.
      § 3306(b)(2)(A));
      (3) any employer payment for sickness, accident disability or their
      medical or hospital costs, made more than six calendar months after the
      last month the claimant worked for that employer;
      (4) retirement and similar plan payments that 26 U.S.C. § 3306(b)(5)(A)
      to (G) excluded on January 1, 1985;
      (5) noncash pay for farm work; and
      (6) an employer's supplemental payments under an approved shared work
      plan, other than for work done.
      Section 607(B) says "remuneration", not "wages", so whether that list
      applies is not settled. Leaving these payments out is the model's
      choice. Section 235 also caps yearly taxable wages, but only for
      employer contributions, so do not cap the pay entered.
    - Not settled: vacation and holiday pay, sick or disability pay that is
      not on that list, pay in lieu of notice, back pay for time not worked,
      and tips not reported to the employer, which § 234 says are not wages.
      The model counts whatever is entered.
    - Military service: enter the pay and allowances in the federal schedule
      that 5 U.S.C. § 8521(a)(2) describes, not actual pay or basic pay alone.
      Use the pay grade at the latest discharge or release, and the schedule
      that applied when the first claim for the new benefit year was filed.
      The federal law sets base-period wages that way; doing the same for this
      test is the model's choice.
    - Work after the new claim is filed: the statute sets no end date and bars
      benefits week by week, so count it. If later work is what meets the
      test, count in weeks_unemployed only the weeks from then on, the unpaid
      waiting week included: a barred week cannot be the waiting week
      (§ 500(D)(3)). Whether the earlier weeks become payable is not settled;
      leaving them out is the model's choice.
    - The claim-history inputs carry over: a later year without its own values
      keeps the last ones entered, in the same dollars. For a claim that
      continues past January 1, keep describing the same earlier benefit year,
      add to the total any pay earned after the entry was made, and do not
      mark the claim's own benefit year as an earlier one. Enter its original
      il_ui_high_quarter_wages, il_ui_second_high_quarter_wages and
      il_ui_base_period_wages again too: unlike the pay since the earlier
      year, they grow with incomes when carried over, which can raise the
      weekly benefit amount and so the test. Also enter the new year's own
      weeks_unemployed, which otherwise keeps the last number entered, and
      il_ui_gross_weekly_earnings, which grows with incomes when carried over,
      so enter it even if it has not changed. The payments still will not match
      a continuing claim: in each calendar year the model charges a new waiting
      week and gives a new maximum benefit, whatever the claim has already
      used.
    - Claims that run into 2029 or 2030: the 47% rate, which sets the weekly
      benefit amount and its maximum, falls to 40.8% for benefit years that
      begin in 2029 only (§ 401(I)(B)), but the model uses the simulated
      year's rate for both. So the test is too low in 2029 for a claim that
      began in 2028, and too high in 2030 for one that began in 2029, unless
      both rates give the $51 minimum. By law the maximum weekly benefit
      amount can change each January 1, even within a benefit year
      (§ 401(I)(B)(2)). The model applies the simulated year's maximum to this
      test too; whether the law does is not settled.
    - For a different claim, enter that claim's own history: if the claim
      entered before it paid benefits, that claim's benefit year is now the
      earlier one. Enter every history input again, with false or zero for one
      that does not apply: each keeps the last value entered. Set the history
      inputs to false and zero only if no earlier year paid benefits under
      Illinois's law.

    Not modeled:
        Alternate or extended base periods, interstate or combined-wage
        claims, non-monetary eligibility, disqualifications, offsets for
        pensions, pay in lieu of notice, workers' compensation, holiday or
        vacation pay, workday proration, Extended Benefits (to which the
        § 607(B) test does not apply, § 409(D)(1)), training extensions, or
        work sharing. Ordinary severance is exempt. Dependent support,
        90-day inability to work for adult children, and the filing order of
        two parents are unavailable at claim-week resolution. A spouse with no
        entered Illinois base-period wages is treated as monetarily ineligible
        and therefore as a dependent nonworking spouse, whatever the spouse
        earns, so enter the spouse's wage inputs to apply Section 500(E). Uses
        one weekly earnings amount and one dependent status for the claim and
        one claim per year, and treats all weeks unemployed in the year as
        falling in that claim's benefit year. Claim-year rates and
        payment-year ceilings are aligned to the same calendar year. Insured
        wages for the standard base period are supplied directly, excluding
        wages used for prior paid claims (il_ui_base_period_wages). Years
        after 2026 reuse the 2026 statewide average weekly wage and dependent
        child allowance rate until IDES publishes later benefit tables.

    Microsimulation limitation:
        The wage and claim-history inputs default to zero or false and are not
        imputed in the national dataset, so the program is inert in dataset
        runs.
    """

    value_type = float
    entity = Person
    label = "Illinois Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "il_ui_monetarily_eligible"
    reference = (
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K402.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K403.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K500.html",
        # Later benefit years: the test, then the sections behind its notes
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K607.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K202.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K234.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K235.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K242.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K401.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K409.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K703.html",
        # 56 Ill. Adm. Code 2720.105, 2920.66 and 2920.69
        "https://www.ilga.gov/agencies/JCAR/EntirePart?titlepart=05602720",
        "https://www.ilga.gov/ftp/JCAR/AdminCode/056/056029200A00660R.html",
        "https://www.ilga.gov/ftp/JCAR/AdminCode/056/056029200A00690R.html",
        # The state's guide to the Act, digest of precedents and handbook
        "https://ides.illinois.gov/content/dam/soi/en/web/ides/ides_forms_and_publications/ui-law-handbook/GuidetoUIAct.pdf#page=47",
        "https://ides.illinois.gov/content/dam/soi/en/web/ides/ides_forms_and_publications/ui-law-handbook/digest-adjudication-precedents.pdf#page=334",
        "https://ides.illinois.gov/unemployment/resources/unemployment-insurance-benefit-handbook/ui-benefit-handbook----eligibility.html",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://www.law.cornell.edu/uscode/text/26/3306",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.il.ides.unemployment_insurance
        weekly_payable = person("il_ui_weekly_payable", period)
        maximum_benefit = person("il_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # 820 ILCS 405/403 limits the benefit-year total, not the weeks paid.
        weeks_paid = max_(weeks_unemployed - p.duration.waiting_weeks, 0)
        return min_(weekly_payable * weeks_paid, maximum_benefit)
