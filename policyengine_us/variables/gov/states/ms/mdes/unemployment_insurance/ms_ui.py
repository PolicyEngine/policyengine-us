from policyengine_us.model_api import *


class ms_ui(Variable):
    """Annual Mississippi regular Unemployment Insurance benefit under the
    Mississippi Employment Security Law (Miss. Code Ann. Title 71, Ch. 5).
    Implements the § 71-5-511(e) monetary eligibility tests, the § 71-5-503
    weekly benefit amount (1/26 of high-quarter wages, $30 minimum, $235
    maximum), the § 71-5-505(1) partial benefit ($40 earnings disregard), the
    § 71-5-505(1) and § 71-5-511(d) unpaid one-week waiting period, and the
    § 71-5-507 maximum benefit amount (lesser of 26 times the weekly benefit
    amount and one-third of base-period wages). Mississippi has no dependents'
    allowance and no unemployment-rate duration schedule.

    Not modeled: alternate or extended base periods (§ 71-5-11 A defines only
    the regular base period); the annual § 71-5-503 computation of 60% of the
    state average weekly wage (the $235 ceiling for benefit years beginning on
    or after July 1, 2009 is used, the maximum MDES publishes); non-monetary
    eligibility under § 71-5-511(a)-(c) (registration, reemployment services,
    able, available and actively seeking work); the § 71-5-511(f) second
    benefit year requalification (8 times the prior weekly benefit amount);
    the § 71-5-505(2) waiver of the waiting week after a presidential major
    disaster declaration; § 71-5-513 disqualifications; offsets, including the
    § 71-5-513 A(6) pension offset; the § 71-5-509 seasonal-worker rules; the
    § 71-5-11 Q(1) full-time-work test for part-total weeks (claimed weeks are
    assumed to be weeks of less than full-time work); combined-wage and
    interstate claims; Extended Benefits, training extensions and work
    sharing. The calendar year is treated as one benefit year, with the
    weekly benefit amount fixed for that year (§ 71-5-503).

    Microsim limitation: the wage inputs (high-quarter wages, base-period
    wages, quarters with wages and gross weekly earnings) default to 0 and are
    not imputed in the national dataset, so the program is inert in dataset
    runs and produces nonzero benefits only when those inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "Mississippi Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ms_ui_monetarily_eligible"
    reference = (
        # PDF pages 84-88
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=84",
        "https://mdes.ms.gov/unemployment-claims/benefit-information/benefit-eligibility-requirements/",
        "https://mdes.ms.gov/unemployment-faqs/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ms.mdes.unemployment_insurance
        weekly_payable = person("ms_ui_weekly_payable", period)
        maximum_benefit_amount = person("ms_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # § 71-5-505(1) and § 71-5-511(d): one unpaid waiting week.
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        # § 71-5-507 limits the dollar total, not the count of weeks: the
        # individual "shall be entitled during any benefit year to a total
        # amount of regular benefits equal to twenty-six (26) times his weekly
        # benefit amount or one-third ( ⅓ ) of his total wages for insured
        # work paid during his base period, whichever is the lesser." A
        # partial claimant keeps drawing reduced payments until that total is
        # used up.
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
