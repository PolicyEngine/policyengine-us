from policyengine_us.model_api import *


class ca_ui(Variable):
    """Annual California regular Unemployment Insurance benefit.

    Implements monetary eligibility and maximum benefit dollars (§ 1281),
    weekly benefit amount (§ 1280), partial benefits (§§ 1252, 1279), the
    one-week unpaid waiting period (§ 1253(d)), and the benefit year (§ 1276).
    The maximum number of full-benefit-week equivalents is 26, with fewer
    when the base-period wages cap binds; no separate minimum duration is
    imposed, and partial benefit weeks may continue until the award runs out
    or the benefit year ends.

    Not modeled: alternate and extended base periods; non-monetary
    eligibility (including less-than-full-time work, availability and work
    search); disqualifications; pension, severance, workers' compensation
    and other offsets; Extended Benefits and training extensions; work
    sharing; combined-wage and interstate claims; waiting-period emergency
    waivers and carryover between benefit years (§ 1254); and subsequent
    claim requalification and overlapping claim-year rules (§§ 1277–1277.5);
    and the special unemployment rules for jury or witness service.
    The caller supplies covered earnings, excluding payments specified in
    § 1279(c).
    The model assumes one new claim and constant weekly earnings throughout
    the claimed unemployment period, without tracking claim dates or
    separate benefit-year balances.

    Microsimulation limitation: quarterly and base-period wage inputs and
    weekly earnings default to 0 and are not imputed in the national dataset,
    so the program is inert in dataset runs and produces nonzero benefits
    only when the necessary inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "California unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ca_ui_monetarily_eligible"
    reference = (
        "https://www.leginfo.ca.gov/pub/07-08/bill/asm/ab_0751-0800/ab_798_bill_20071005_chaptered.html",
        "https://law.justia.com/codes/california/code-uic/division-1/part-1/chapter-5/article-1/section-1253/",
        "https://law.justia.com/codes/california/code-uic/division-1/part-1/chapter-5/article-2/section-1276/",
        "https://edd.ca.gov/siteassets/files/pdf_pub_ctr/de2320.pdf#page=3",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.edd.unemployment_insurance.duration
        weekly_payable = person("ca_ui_weekly_payable", period)
        mba = person("ca_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        weeks_paid = clip(
            weeks_unemployed - p.waiting_weeks,
            0,
            p.benefit_year_weeks - p.waiting_weeks,
        )
        return min_(weekly_payable * weeks_paid, mba)
