from policyengine_us.model_api import *


class al_ui(Variable):
    documentation = """
    Annual Alabama regular Unemployment Insurance benefit under the Code of
    Alabama 1975, Title 25, Chapter 4, Article 4. Implements the § 25-4-72(b)
    weekly benefit amount (one twenty-sixth of the average of the two highest
    base-period quarters, no amount at $44.50 or less before rounding,
    fractions of 50 cents or less dropped, $275 maximum), § 25-4-77(a)(6)
    monetary eligibility (base-period wages of at least one and one-half
    times high-quarter wages, plus a weekly benefit amount, and new insured
    wages for a claimant paid in a prior benefit year), the § 25-4-73(a)
    weekly payment (wages above one third of the weekly benefit amount reduce
    it dollar for dollar), the § 25-4-73(c) unpaid waiting week, and the
    § 25-4-74(a) maximum benefit amount (the lesser of 14 to 20 times the
    weekly benefit amount and one fourth of base-period wages). Sections
    25-4-72 and 25-4-73 provide no dependents' allowance.

    Total benefits: § 25-4-74(a) entitles a claimant to "a total amount of
    benefits" in a benefit year, a dollar sum. The 14 to 20 times the weekly
    benefit amount sets that sum and does not limit the number of weeks paid,
    so a partially unemployed claimant keeps drawing reduced payments until
    the sum is used up or the benefit year ends. The waiting week is the first
    compensable week of the one-year benefit year (§ 25-4-3), so at most 51
    weeks are paid; the waiting week does not reduce the maximum benefit
    amount.

    Inputs: weeks_unemployed counts the claim's weeks of total or partial
    unemployment as § 25-4-71 defines them (no services and no wages payable,
    or less than full-time work with wages payable below the weekly benefit
    amount), including the waiting week. al_ui_gross_weekly_earnings holds one
    representative week's wages, applied to every claimed week. The wage
    inputs describe the regular base period of § 25-4-1.

    Later benefit years: a claimant paid in a prior benefit year needs insured
    wages, earned since that year began, of at least eight times its weekly
    benefit amount (§ 25-4-77(a)(6)). Enter that history in
    unemployment_insurance_received_in_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount and
    unemployment_insurance_insured_wages_since_prior_benefit_year.
    The defaults describe a first claim. A claimant marked as paid in a prior
    benefit year whose prior weekly benefit amount is left at zero gets no
    benefits. Insured work after the new claim is filed counts in Alabama,
    because the bar lasts only "until" the wages are earned, so include those
    wages in the third input. The model applies the test once, to the whole
    claim: for a claimant who meets it only after filing, count in
    weeks_unemployed only the weeks from then on. For example, a claimant with
    a prior amount of $275 and $2,100 of these wages at filing who then earns
    $100 more enters $2,200 and the weeks after reaching it.

    One claim a year: each year's inputs describe one claim whose benefit
    year the simulated calendar year covers. The claim starts from the full
    maximum benefit amount and serves its waiting week in that year. Nothing
    carries across January 1: a claim that spans two calendar years, run year
    by year, is computed as if each year began a new benefit year, so it is
    charged a second waiting week and can pay more than one benefit year's
    maximum.

    Parameters are read on January 1 of the simulated year; no Alabama UI
    parameter changes during 2026. The 14 to 20 multiple follows the state's
    average unemployment rate, which § 25-4-74(d) defines as the average of
    the most recent third calendar quarter's seasonally adjusted statewide
    rates as published by the Department of Workforce. The section names no
    date from which a newly published quarter governs claims, so the model
    uses the quarter published by January 1: 2026 uses July-September 2025
    (2.9%) and 2027 uses July-September 2026 (3.4333%), both 14 times the
    weekly benefit amount. A claim filed in October through December, after
    the September rate is published, keeps the earlier quarter in the model;
    a filing-date reading would use the newer quarter, which also gives 14 in
    2026. The rate series starts in 2026, so al_ui computes from 2026, the
    year it enters modeled unemployment compensation.

    Rounding: amounts are computed in whole cents. Sections 25-4-73(a) and
    25-4-74(a) round the weekly payment and the maximum benefit amount to the
    nearest dollar without a tie rule; the model rounds an exact 50 cents up.

    Not modeled: an alternate or extended base period (§ 25-4-1 defines only
    the regular base period); the § 25-4-76(c) maritime-worker rule (a weekly
    benefit amount from average quarterly earnings); non-monetary eligibility; § 25-4-78 disqualifications;
    pension, severance, workers' compensation and other offsets; the five
    added weeks in approved training (§ 25-4-74(f)); Extended Benefits
    (§ 25-4-75), federal emergency programs and COVID-era waivers; work
    sharing; and interstate and combined-wage claims (the model pays only
    members of Alabama households, under Alabama's rules).

    Microsimulation limitation: the wage, weekly-earnings and claim-history
    inputs default to zero and are not imputed, so the program is inert in
    dataset runs unless those inputs are supplied. weeks_unemployed alone pays
    nothing.
    """

    value_type = float
    entity = Person
    label = "Alabama Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "al_ui_monetarily_eligible"
    reference = (
        "https://alaleg.gov/code-of-alabama?section=25-4-3",
        "https://alaleg.gov/code-of-alabama?section=25-4-73",
        "https://alaleg.gov/code-of-alabama?section=25-4-74",
        "https://workforce.alabama.gov/unemployment/faq/",
        "https://adol.alabama.gov/wp-content/uploads/2024/07/2025-11-Online-BRI-Eng-Lrg-Font.pdf#page=13",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dol.unemployment_insurance
        # § 25-4-73(c): the first compensable week is an unpaid waiting week.
        # § 25-4-3 makes the benefit year one year, so the waiting week and
        # the paid weeks fit within WEEKS_IN_YEAR weeks.
        weeks_paid = clip(
            person("weeks_unemployed", period) - p.waiting_weeks,
            0,
            WEEKS_IN_YEAR - p.waiting_weeks,
        )
        # § 25-4-74(a) limits "a total amount of benefits", a dollar sum, not
        # the number of weeks paid.
        return min_(
            weeks_paid * person("al_ui_weekly_payable", period),
            person("al_ui_maximum_benefit_amount", period),
        )
