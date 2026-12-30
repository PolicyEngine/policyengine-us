from policyengine_us.model_api import *


class ia_ui(Variable):
    documentation = """
    Annual Iowa regular Unemployment Insurance benefit under Iowa Code
    chapter 96: the weekly payment for each week of weeks_unemployed, up to the
    maximum benefit amount. Iowa has no waiting week, so none is deducted.

    Later benefit years: a claimant paid in the prior benefit year needs wages
    for insured work, done and paid during or after that year, of at least
    eight times that year's weekly benefit amount (§ 96.4(4)(c), rule
    871-24.23). Enter that history in
    unemployment_insurance_received_in_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount and
    unemployment_insurance_insured_wages_since_prior_benefit_year.
    The defaults describe a first claim. A later year without its own values
    keeps the last history entered, so when the claim changes, enter the new
    claim's history or set these inputs to false and zero.
    - Prior amount: enter the full weekly benefit amount set for the prior
      benefit year. It already reflects that year's dependents. If Iowa later
      corrected it, enter the corrected amount: § 96.1A(42) sets one amount
      for the whole year, though no text applies that to this test. A claimant
      marked as paid whose prior amount is left at zero gets no benefits.
    - Wages to include: railroad work, federal civilian work (rule
      871-24.1(19)) and part-time insured work since the prior benefit year
      began.
    - Work insured only by another state: include it if it is subject to the
      federal unemployment tax and the employer also has or had workers in
      Iowa, and otherwise leave it out. Section 96.1A(26) defines insured work
      as "employment for employers", paragraph (16)(b)(5) can be read to make
      federally taxed service employment wherever it is done, and subsection
      15 reaches only employers with service "within this state". Also leave
      it out if the employer is an employer under Iowa's law solely because of
      that federal tax and has proved to Iowa that its workers "have been and
      will be duly covered and insured" under another state's unemployment law
      (§ 96.1A(14)(g)). Iowa may refuse even the wages included here:
      paragraph (16)(b) opens with service "performed within or both within
      and without this state", and the claimant handbook's glossary asks for
      work for an employer subject to Iowa's law. For claims before February
      12, 2025, include all of it, because rule 871-24.31(3) then said
      "insured work in any state".
    - Wages to leave out: vacation pay, severance pay and bonuses (rule
      871-24.23(2)); self-employment and contractor income; and pay for work
      done before the prior benefit year began.
    - Payments under a separation agreement: leave out what is paid because
      the job ended, as severance pay. Include ordinary wages for insured work
      done since the prior benefit year began, even if the agreement is what
      pays them. The Iowa Court of Appeals found that one claimant's
      separation agreement payments were not "paid wages for insured work"
      (No. 19-0664, October 21, 2020), without saying what they were for.
    - Back pay awards: the law does not settle whether they count. Until
      February 12, 2025, rule 871-24.31(2) asked that a claimant "have worked
      in (except in back pay awards) and have been paid wages for insured
      work", which can be read either way. The current rule does not mention
      them. The model counts whatever is entered.
    - Work after the new claim is filed counts, because the statute sets no
      end date and the rule lifts the bar once the wages are verified. The
      model applies the test once, to the whole claim, so for a claimant who
      meets it only after filing, include the later wages and count in
      weeks_unemployed only the weeks from then on. For example, a claimant
      with a prior amount of $450 needs $3,600. One with $3,000 at filing who
      then earns and is paid $600 more enters $3,600 and the weeks after
      reaching it.
    - Only the most recent earlier benefit year is tested. The law does not
      settle whether an older paid year counts when the most recent one had no
      payment.
    - An earlier claim counts only if Iowa paid it, including a combined-wage
      claim Iowa paid (rule 871-24.30(1)(d)), because § 96.1A(5) defines
      benefits as payments under Iowa's chapter. Skip a claim another state
      paid: enter the most recent earlier Iowa benefit year, and leave
      unemployment_insurance_received_in_prior_benefit_year false if there is
      none.
    - A claimant who fails shows a weekly benefit amount and a maximum of
      zero, as for any other failed wage test here, though Iowa may still set
      them.

    Not modeled: alternate base periods; non-monetary eligibility,
    disqualifications, and offsets; business-closing benefits; Extended
    Benefits and training extensions; work sharing; and part-time-worker
    provisions.

    Dependents: the model counts the current-year tax unit's dependents, not
    those on the preceding year's return; it ignores the 10-day window for
    adding dependents after the initial claim; and it does not enforce the
    bars on claiming one dependent on two concurrent benefit years or a
    spouse who lists the claimant as a dependent.

    Years: the maximum and minimum weekly benefit amounts and the quarter wage
    minimums change on the first day of the first full week in July. Enter
    the benefit-year start day to use those limits, otherwise the period's
    first day applies. Those values start with
    benefit years beginning July 2, 2023, so periods before 2024 are not
    modeled.

    Microsimulation limitation: the quarterly wage, weekly-earnings and
    claim-history inputs default to 0 and are not imputed, so this program is
    inert in dataset runs unless those inputs are supplied. weeks_unemployed
    alone pays nothing.
    """

    value_type = float
    entity = Person
    label = "Iowa Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ia_ui_monetarily_eligible"
    reference = (
        "https://www.legis.iowa.gov/docs/code/2026/96.3.pdf",
        "https://www.legis.iowa.gov/docs/code/2026/96.4.pdf",
        "https://www.legis.iowa.gov/docs/code/2026/96.1A.pdf#page=3",
        "https://www.legis.iowa.gov/docs/iac/rule/01-08-2025.871.24.23.pdf",
        "https://www.legis.iowa.gov/docs/iac/chapter/11-25-2026.871.24.pdf#page=34",
        "https://www.legis.iowa.gov/docs/iac/rule/08-02-2017.871.24.31.pdf",
        "https://www.iowacourts.gov/courtcases/10304/embed/CourtAppealsOpinion",
    )

    def formula(person, period, parameters):
        weekly = person("ia_ui_weekly_payable", period)
        weeks = person("weeks_unemployed", period)
        maximum = person("ia_ui_maximum_benefit_amount", period)
        return min_(weekly * weeks, maximum)
