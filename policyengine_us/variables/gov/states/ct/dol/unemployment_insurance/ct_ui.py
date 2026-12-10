from policyengine_us.model_api import *


class ct_ui(Variable):
    """Annual Connecticut Unemployment Insurance benefit. Implements monetary
    eligibility (Conn. Gen. Stat. § 31-235(a)(3)), the total unemployment
    benefit rate with its minimum and maximum (§ 31-231a), the dependency
    allowance (§ 31-234), total and partial weekly benefits (§§ 31-228,
    31-229), the benefit year (§ 31-230(a)) and the maximum benefit amount
    (§ 31-231b).

    Each set of inputs describes one claim whose benefit year the simulated
    calendar year covers, with constant weekly earnings, starting from the
    full maximum benefit amount. weeks_unemployed counts only weeks of
    unemployment as chapter 567 defines them. In a week of total
    unemployment the claimant performs no services for which remuneration is
    payable, except service for a town, city or other political subdivision
    in lieu of a delinquent tax "and for which no other remuneration is
    payable", and engages in no self-employment (§ 31-228). A week of partial
    unemployment is "any week of less than full-time work" in which
    remuneration is less than one and one-half times the rate "rounded to the
    next highest dollar" (§ 31-229). A week of full-time work is not a week
    of unemployment whatever it pays, so it does not belong in
    weeks_unemployed, and ct_ui_gross_weekly_earnings describes a
    representative week of less than full-time work. Counted weeks remain
    subject to the partial-benefit reduction and to the maximum benefit
    amount, so a counted partial week can pay $0 and no benefit is paid once
    the maximum is used up.

    Weekly benefits are paid for every week in weeks_unemployed up to the 52
    weeks of a benefit year: § 31-230(a) runs the benefit year from the week
    of the claim "through the Saturday of the fifty-first week following".
    Chapter 567 contains no waiting-period provision, and U.S. DOL's
    Comparison of State UI Laws (Table 3-7) lists no waiting period for
    Connecticut, so no week is deducted. § 31-231b separately limits the
    dollar total of benefits, not the number of weeks paid, so a partial
    claimant keeps drawing reduced benefits beyond 26 weeks until twenty-six
    times the rate is used up or the benefit year ends; CT DOL's benefits
    guide says a partial claimant "may receive benefits for more than 26 weeks
    but is still limited to the same maximum benefits". The dependency
    allowance is paid "in addition to the unemployment benefits otherwise
    payable" and is not part of the rate (§ 31-234), so it is added on top of
    the capped benefits for each week in which a benefit is payable, including
    the final week that exhausts the maximum benefit amount. This follows U.S.
    DOL's Table 3-11, which gives Connecticut's 2023 maximum benefit as
    $18,278 to $20,228, twenty-six times the maximum rate without and with
    the $75 allowance.

    Rates and limits are the parameters in force on January 1 of the period.
    Under § 31-231a(b)(4)(A), any increase in the maximum rate takes effect
    on the first Sunday in October, and the maximum does not increase for
    benefit years beginning from the first Sunday in October 2024 until the
    first Sunday in October 2028. wba/max_amount.yaml keeps the true October
    dates, so the model applies an increase from the next calendar year's
    run. For example, CT DOL gives a claimant whose uncapped rate is $730 and
    whose claim is effective on October 1, 2023 a $721 rate ("new claims
    effective on or after October 1, 2023"); the model's maximum is $703 in
    a 2023 run and $721 in a separate 2024 run.

    Not modeled: a claim whose benefit year spans two calendar years (no
    balance or prior payments carry across January 1, and each period uses
    the rates in force on its January 1); the 53rd week that § 31-230(a) adds
    when a benefit year would otherwise end before the end of the third
    complete calendar quarter after the one it began in; the alternative base
    period (§ 31-230(b)) and the base period for claimants receiving workers'
    compensation or on sick or disability leave (§ 31-230(a)); interstate
    claims: the model treats a Connecticut resident as a Connecticut claimant
    and gives no Connecticut benefit to a nonresident whose service was
    localized in Connecticut (§ 31-222(a)(2)), and combined wage claims
    (§ 31-255) are not modeled; the $15 minimum rate that applies while the
    federal government pays a fully federally funded supplement
    (§ 31-231a(a)(2)-(3), (b)(2)-(3)) and other emergency (COVID-era)
    waivers; the regulation's NCCI codes that identify construction workers
    (§ 31-231a(c); ct_ui_construction_worker is an input); non-monetary
    eligibility (able, available and work search, registration, reemployment
    services, § 31-235(a)(1), (2) and (4)); the § 31-235 rule for
    involuntarily retired claimants aged 62 or older; disqualifications
    (§ 31-236); requalification for a second benefit year; offsets for
    pensions, severance and other deductible payments; the § 31-229
    exclusion of services performed in lieu of delinquent municipal taxes;
    mid-year changes in dependents and a spouse living apart from the
    claimant; the dependency allowance approximations listed in
    ct_ui_dependent_allowance; Extended Benefits and other extensions
    (§§ 31-232b to 31-232k); training extensions; and Shared Work.

    Microsimulation limitation: the wage and earnings inputs
    (ct_ui_high_quarter_wages, ct_ui_second_high_quarter_wages,
    ct_ui_base_period_wages, ct_ui_gross_weekly_earnings and
    ct_ui_construction_worker) default to 0 or false and are not imputed in
    the national dataset, so the program is inert in dataset runs and
    produces nonzero benefits only when those inputs are supplied through the
    household calculator.
    """

    value_type = float
    entity = Person
    label = "Connecticut unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ct_ui_monetarily_eligible"
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-231b",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-230",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-229",
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
        "https://oui.doleta.gov/unemploy/pdf/uilawcompar/2023/monetary.pdf#page=26",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dol.unemployment_insurance
        weekly_payable = person("ct_ui_weekly_payable", period)
        dependent_allowance = person("ct_ui_dependent_allowance", period)
        maximum_benefit_amount = person("ct_ui_maximum_benefit_amount", period)
        # No waiting week. § 31-230(a): only weeks within the 52-week benefit
        # year are paid; guard against negative weeks.
        weeks_claimed = clip(
            person("weeks_unemployed", period), 0, p.benefit_year_weeks
        )
        # § 31-231b separately caps the dollar total of benefits in the
        # benefit year.
        benefits = min_(weekly_payable * weeks_claimed, maximum_benefit_amount)
        # § 31-234: the allowance is paid for each week in which a benefit is
        # payable, which ends once the maximum benefit amount is used up.
        weeks_until_exhausted = np.ceil(
            maximum_benefit_amount / max_(weekly_payable, 1)
        )
        weeks_with_benefit = where(
            weekly_payable > 0, min_(weeks_claimed, weeks_until_exhausted), 0
        )
        return benefits + dependent_allowance * weeks_with_benefit
