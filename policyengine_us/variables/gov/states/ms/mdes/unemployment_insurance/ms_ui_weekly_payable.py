from policyengine_us.model_api import *


class ms_ui_weekly_payable(Variable):
    """Benefit payable for one claimed week of total or part-total
    unemployment under Miss. Code Ann. § 71-5-505(1): the weekly benefit
    amount less weekly wages in excess of $40, computed to the next lower
    dollar. The formula does not test hours worked: weeks_unemployed counts
    only weeks of unemployment as § 71-5-11 Q defines them (under Q(1), no
    services and no wages payable for the week, or less than full-time work
    with wages payable below the weekly benefit amount plus $40; under
    Q(3)-(5), also a week of partly paid official administrative leave), and
    the earnings input describes one such week. The statute's $40 disregard governs;
    MDES's 2023 Rapid Response guide describes deducting two-thirds of gross
    earnings instead (source-conflict candidate
    us-ms:ui-partial-earnings-two-thirds).
    """

    value_type = float
    entity = Person
    label = "Mississippi UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ms_ui_monetarily_eligible"
    reference = (
        # PDF pages 21-22, 85, 157
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=21",
        "https://mdes.ms.gov/unemployment-claims/benefit-information/properly-report-earnings/",
        "https://mdes.ms.gov/media/409515/rapidresponseresourcebookv42_06012023_web.pdf#page=21",
    )

    def formula(person, period, parameters):
        # § 71-5-505(1): the weekly benefit amount less the part of the week's
        # wages in excess of $40, computed to the next lower dollar. With a
        # $100 weekly benefit amount, $140 is the statutory cutoff: a week
        # with wages of $140 or more is not a week of unemployment under
        # § 71-5-11 Q(1) and cannot serve as the § 71-5-505(1) waiting week.
        # Rounding can make the payment zero just below that cutoff: wages of
        # $139.50 leave $0.50, which rounds down to $0, yet an otherwise eligible week
        # of less than full-time work at that wage is still a week of
        # unemployment and can serve as the waiting week. Hours are not tested
        # here; weeks_unemployed carries the § 71-5-11 Q(1) definition of a
        # week of unemployment.
        # Candidate: us-ms:ui-part-total-unemployment-hours
        p = parameters(period).gov.states.ms.mdes.unemployment_insurance.partial
        weekly_benefit_amount = person("ms_ui_weekly_benefit_amount", period)
        gross_weekly_earnings = max_(person("ms_ui_gross_weekly_earnings", period), 0)
        # Candidate: us-ms:ui-partial-earnings-two-thirds
        earnings_reduction = max_(gross_weekly_earnings - p.disregard, 0)
        return np.floor(max_(weekly_benefit_amount - earnings_reduction, 0))
