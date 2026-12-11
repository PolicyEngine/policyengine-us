from policyengine_us.model_api import *


class mt_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Montana UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "mt_ui_monetarily_eligible"
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0020/0390-0510-0220-0020.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0010/0390-0510-0210-0010.html",
        "https://uid.dli.mt.gov/claimants/partial-benefit-calculator",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.dli.unemployment_insurance.partial
        weekly_benefit_amount = person("mt_ui_weekly_benefit_amount", period)
        gross_weekly_earnings = max_(person("mt_ui_gross_weekly_earnings", period), 0)
        # MCA 39-51-2202: the weekly benefit amount less 50% of wages earned
        # above one-fourth of the weekly benefit amount, with the wages and the
        # one-fourth amount each rounded down to a whole dollar. The statute
        # does not round the resulting payment, so half dollars are kept.
        # Candidate: us-mt:ui-partial-payment-rounding
        rounded_earnings = np.floor(gross_weekly_earnings)
        disregard = np.floor(weekly_benefit_amount * p.disregard_rate)
        reduction = p.reduction_rate * max_(rounded_earnings - disregard, 0)
        partial_payment = max_(weekly_benefit_amount - reduction, 0)
        # MCA 39-51-2101(1)(b)(ii): a week counts as unemployment only if
        # wages are less than two times the weekly benefit amount.
        is_unemployed_week = (
            gross_weekly_earnings < p.earnings_limit_multiplier * weekly_benefit_amount
        )
        return where(is_unemployed_week, partial_payment, 0)
