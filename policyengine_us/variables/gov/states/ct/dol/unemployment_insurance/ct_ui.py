from policyengine_us.model_api import *


class ct_ui(Variable):
    """Annual Connecticut Unemployment Insurance benefit. Implements monetary
    eligibility (Conn. Gen. Stat. § 31-235(a)(3)), the total unemployment
    benefit rate with its minimum and maximum (§ 31-231a), the dependency
    allowance (§ 31-234), total and partial weekly benefits (§§ 31-228,
    31-229) and the maximum benefit amount (§ 31-231b).

    Weekly benefits are paid for every week in weeks_unemployed: chapter 567
    contains no waiting-period provision, and U.S. DOL's Comparison of State
    UI Laws (Table 3-7) lists no waiting period for Connecticut, so no week is
    deducted. § 31-231b limits the total of benefits, not the number of weeks
    paid, so a partial claimant keeps drawing reduced benefits beyond 26 weeks
    until twenty-six times the rate is used up; CT DOL's benefits guide says a
    partial claimant "may receive benefits for more than 26 weeks but is still
    limited to the same maximum benefits". The dependency allowance is paid
    "in addition to the unemployment benefits otherwise payable" and is not
    part of the rate (§ 31-234), so it is added on top of the capped benefits
    for each week in which a benefit is payable, including the final week that
    exhausts the maximum benefit amount. This follows U.S. DOL's Table 3-11,
    which gives Connecticut's 2023 maximum benefit as $18,278 to $20,228,
    twenty-six times the maximum rate without and with the $75 allowance.

    Not modeled: the alternative base period (§ 31-230(b)) and the base
    period for claimants receiving workers' compensation or on sick or
    disability leave (§ 31-230(a)); combined wage claims (§ 31-255); the $15
    minimum rate that applies while the federal government pays a fully
    federally funded supplement (§ 31-231a(a)(2)-(3), (b)(2)-(3)); the
    regulation's NCCI codes that identify construction workers (§ 31-231a(c);
    ct_ui_construction_worker is an input); non-monetary eligibility (able,
    available and work search, registration, reemployment services,
    § 31-235(a)(1), (2) and (4)); the § 31-235 rule for involuntarily retired
    claimants aged 62 or older; disqualifications (§ 31-236); requalification
    for a second benefit year; offsets for pensions, severance and other
    deductible payments; the § 31-229 exclusion of services performed in lieu
    of delinquent municipal taxes; mid-year changes in dependents and a
    spouse living apart from the claimant; the § 31-234 limit of the
    dependency allowance to children (every tax-unit dependent who meets the
    age, student or disability test counts; that covers a child in the
    claimant's legal guardianship or care, which CT DOL's benefits guide also
    accepts, but also dependents who are not children, such as a disabled
    parent or adult sibling); Extended Benefits and other extensions
    (§§ 31-232b to 31-232k); training extensions; Shared Work; and benefit
    years that span two calendar years (all weeks use the rates in force on
    January 1 of the period).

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
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
        "https://oui.doleta.gov/unemploy/pdf/uilawcompar/2023/monetary.pdf#page=26",
    )

    def formula(person, period, parameters):
        weekly_payable = person("ct_ui_weekly_payable", period)
        dependent_allowance = person("ct_ui_dependent_allowance", period)
        maximum_benefit_amount = person("ct_ui_maximum_benefit_amount", period)
        # No waiting week; guard against negative weeks.
        weeks_claimed = max_(person("weeks_unemployed", period), 0)
        # § 31-231b caps the dollar total of benefits in the benefit year.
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
