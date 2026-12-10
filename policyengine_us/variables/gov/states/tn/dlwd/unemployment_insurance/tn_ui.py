from policyengine_us.model_api import *


class tn_ui(Variable):
    """Annual Tennessee regular Unemployment Insurance benefit.

    Not modeled: alternate and extended base periods, non-monetary
    eligibility, disqualifications, pension, severance and workers'
    compensation offsets, Extended Benefits, training extensions, work
    sharing, combined-wage claims, the National Guard remuneration
    exception, and requalification for successive benefit years
    (Tenn. Code Ann. § 50-7-302(b)(1)).
    The administering agency's exact biannual unemployment rate
    determination dates and reference months are unverified; the two
    2026 calendar-half proxies both yield the confirmed 12-week tier.
    The one-week waiting period is paid retrospectively after four
    consecutive eligible certified weeks (§ 50-7-302(a)(1)(E)); the annual
    model does not track certification or payment timing and does not
    deduct the waiting week. Weekly earnings are assumed constant
    throughout the spell.

    Microsim limitation: the wage inputs default to 0 and are not
    imputed in the national dataset, so the program is inert in dataset
    runs and produces nonzero benefits only when those inputs are
    supplied through the household calculator.
    """

    value_type = float
    entity = Person
    label = "Tennessee Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "tn_ui_monetarily_eligible"
    reference = (
        # PDF pages 285-292
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2025/TNCodeBill_Volume2_2025.pdf#page=285",
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2026/TNCodeBill_Volume2_2026.pdf#page=35",
    )

    def formula_2026(person, period, parameters):
        weekly_payable = person("tn_ui_weekly_payable", period)
        mba = person("tn_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        # The waiting week is ultimately payable, not deducted.
        # The indexed weeks set the full-WBA dollar balance, which partial
        # weeks exhaust more slowly.
        weeks_paid = max_(weeks_unemployed, 0)
        return min_(weekly_payable * weeks_paid, mba)
