from policyengine_us.model_api import *


class ma_ui(Variable):
    documentation = """
    Annual Massachusetts regular Unemployment Insurance benefit.

    Later benefit years. A claimant paid benefits in an earlier Massachusetts
    benefit year can be paid in a later one only if, since that earlier year
    began, "he performed service for an employer subject to this chapter and
    has been paid wages for such service of not less than three times his
    weekly benefit rate for said previous benefit year" (§ 31). A claimant who
    falls short gets no benefits. Enter that history in
    unemployment_insurance_received_in_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount and
    unemployment_insurance_insured_wages_since_prior_benefit_year. The
    defaults describe a first claim.
    - Which earlier year: the last Massachusetts one that paid benefits. A
      year that paid nothing does not trigger the test. Section 31 does not
      say whether a year under another state's law counts; leaving it out is
      the model's choice. If the most recent year paid nothing but an older
      one did, the model uses the older one, because § 31 looks to "the
      previous benefit year during which he received benefits"; we found no
      decision that settles it. The agency's 2020 Adjudication Handbook says
      there is no § 31 issue unless the claimant "received UI benefits in the
      previous benefit year", which can be read to look only at the most
      recent year.
    - Prior rate: that year's full weekly benefit rate, before any reduction
      for earnings and without the dependents' allowance, which § 29(c) pays
      "in addition" and the handbook leaves out of this test. Enter it before
      any § 29(d) pension reduction too; the law does not say which figure
      § 31 uses, so that is the model's choice. If the rate was corrected,
      using the last one in effect is the model's choice. A claimant paid in
      an earlier year whose rate is left at zero gets no benefits.
    - Wages to count: pay for work done since that year began, if it was paid
      before the Sunday that starts the new claim. Section 31 gives no end
      date; this one is from chapter 3 of the handbook. A benefit year
      normally starts on the Sunday before the claim is filed (§ 1(c)).
      Section 31 excludes neither part-time work while drawing benefits nor
      work for the same employer as before, so the model counts both.
    - Wages to leave out: self-employment income; pay for work done before
      that year began; payments that § 1(s)(A) excludes from wages, such as
      workers' compensation, sick pay more than six calendar months after the
      last month worked, noncash tips, cash tips under $20 in a calendar month
      from one employer or not reported to that employer, and employer
      retirement-plan payments; and pay for work that chapter 151A excludes
      from employment, because § 1(s) defines wages as pay for covered
      employment. The handbook would count work that is not covered if the
      employer is subject to the chapter; the model follows the statute.
    - Other limits in ma_ui_base_period_wages: § 1(a) bars using wages twice
      to establish a benefit year, and does not mention § 31. Neither do
      §§ 24A(a), on off-season seasonal pay, and 25(h), on immigration status.
      Whether they limit these wages is not settled. The model counts whatever
      is entered.
    - Severance, salary continuation and back pay for weeks after that year
      began: not settled. A 1994 decision (36 Mass. App. Ct. 215) rejected the
      agency's use of § 31 against a claimant whose lump sum of six months'
      pay the agency had itself spread over the months after he lost his job.
      The court would treat the work as done in the weeks the pay is spread
      over, which supports counting such pay. Two later Board of Review
      decisions did not count settlement payments (0074 1163 88, 2023) or
      severance paid for signing a release (334-FHKF-8D24, 2025). We found no
      source on back pay under § 31.
    - Another state's wages, and federal wages: § 31 does not name them.
      Section 66(c) authorizes arrangements under which work or pay that
      counts under another state's or the federal law is treated as wages for
      employment "for the purpose of determining his rights to benefits under
      this chapter". That supports counting it, but we found no arrangement
      that names § 31. On a claim based on federal civilian or qualifying
      military service, the federal service assigned to Massachusetts counts
      as if Massachusetts law covered it (5 U.S.C. §§ 8502(b) and 8521). For
      military service, enter the pay and allowances in the federal schedule
      that § 8521(a)(2) describes, not actual pay or basic pay alone. Use the
      pay grade at the latest discharge or release, and the schedule that
      applied when the first claim for the new benefit year was filed. The
      model counts whatever is entered.
    - Whether a claimant who falls short can file again at once after earning
      enough is not settled, so the model does not assume it.
    - The claim-history inputs carry over: a later year without its own values
      keeps the last ones entered. For a claim that continues past January 1,
      keep the history it was filed with, and do not mark its own benefit year
      as an earlier one. For a different claim, enter that claim's own
      history: if the claim you described before this one paid benefits, that
      claim's benefit year is now the earlier one. Set the history inputs to
      false and zero only if no earlier Massachusetts year paid benefits.
    - Each calendar year is still worked out on its own. A claim that
      continues past January 1 is charged a new waiting week, given a new
      benefit credit and held to the new year's maximum weekly rate. Enter its
      original ma_ui_base_period_wages, ma_ui_high_quarter_wages and
      ma_ui_second_high_quarter_wages again too: unlike the claim history,
      they grow with incomes when carried over, which can change the weekly
      rate. Also enter the new year's own weeks_unemployed, which otherwise
      keeps the last number entered, and ma_ui_gross_weekly_earnings, which
      grows with incomes when carried over, so enter it even if it has not
      changed.

    Not modeled: alternate and extended base periods, non-monetary
    eligibility, disqualifications, pension, severance and workers'
    compensation offsets, Extended Benefits and the related suspension of
    regular benefits, training extensions, work sharing, combined-wage and
    interstate claims, and the initial-claims-volume trigger. The dependency
    calculation approximates support from household and wage data. It omits
    court-ordered support and adoptions or guardianships without a household
    link, emancipation, and mid-claim changes and transfers. The annual model
    represents an ordinary 52-week benefit year with a single weekly earnings
    input. Section 30(a) caps the benefit credit in dollars, not weeks, so a
    partial claimant keeps receiving payments, allowances included, past 26 or
    30 weeks until the credit runs out or the benefit year ends. Claim
    administration and multiple spells with different earnings are outside
    this calculation.

    The wage and claim-history inputs default to zero or false and are not
    imputed in the national dataset, so the program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Massachusetts unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ma_ui_monetarily_eligible"
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section23",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section29",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section30",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section31",
        # Which wages count toward the § 31 test
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section1",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section66",
        "https://www.masslegalservices.org/system/files/library/Chapter%203%20-%20Monetary%20determinations-%20Final%203-1-2020.pdf",
        # 36 Mass. App. Ct. 215 (1994)
        "https://static.case.law/mass-app-ct/36/cases/0215-01.json",
        "https://www.mass.gov/doc/board-of-review-decision-0074-1163-88/download",
        "https://www.mass.gov/doc/board-of-review-decision-334-fhkf-8d24-0/download",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        # PDF page 35
        "https://www.mass.gov/doc/the-employers-guide-to-unemployment-insurance/download#page=35",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.ma.dua.unemployment_insurance.duration
        weekly_payable = person("ma_ui_weekly_payable", period)
        maximum_benefit = person("ma_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # Payments stop when the § 30(a) credit runs out or the benefit year
        # ends. The 26- or 30-week multiple limits the credit, not the weeks.
        weeks_paid = clip(
            weeks_unemployed - p.waiting_weeks,
            0,
            p.benefit_year_weeks - p.waiting_weeks,
        )
        return min_(weekly_payable * weeks_paid, maximum_benefit)
