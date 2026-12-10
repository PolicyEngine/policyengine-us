from policyengine_us.model_api import *


class ms_ui_weekly_payable(Variable):
    """Benefit payable for one claimed week of total or part-total
    unemployment under Miss. Code Ann. § 71-5-505(1): the weekly benefit
    amount less weekly wages in excess of $40, computed to the next lower
    dollar. The formula does not test hours worked: weeks_unemployed counts
    only weeks of unemployment as § 71-5-11 Q(1) defines them (no work, or
    less than full-time work with wages below the weekly benefit amount plus
    $40), and the earnings input describes one such week. The statute's $40
    disregard governs; MDES's 2023 Rapid Response guide describes deducting
    two-thirds of gross earnings instead (source-conflict candidate
    us-ms:ui-partial-earnings-two-thirds).
    """

    value_type = float
    entity = Person
    label = "Mississippi UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ms_ui_monetarily_eligible"
    reference = (
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=85",
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=21",
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=157",
        "https://mdes.ms.gov/unemployment-claims/benefit-information/properly-report-earnings/",
    )

    def formula(person, period, parameters):
        # § 71-5-505(1): the weekly benefit amount less the part of the week's
        # wages in excess of $40, computed to the next lower dollar. The
        # payment reaches zero when wages reach the weekly benefit amount plus
        # $40. Hours are not tested here; weeks_unemployed carries the
        # § 71-5-11 Q(1) definition of a week of unemployment.
        # Candidate: us-ms:ui-part-total-unemployment-hours
        p = parameters(period).gov.states.ms.mdes.unemployment_insurance.partial
        weekly_benefit_amount = person("ms_ui_weekly_benefit_amount", period)
        gross_weekly_earnings = max_(person("ms_ui_gross_weekly_earnings", period), 0)
        # Candidate: us-ms:ui-partial-earnings-two-thirds
        earnings_reduction = max_(gross_weekly_earnings - p.disregard, 0)
        return np.floor(max_(weekly_benefit_amount - earnings_reduction, 0))
