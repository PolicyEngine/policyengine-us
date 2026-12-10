from policyengine_us.model_api import *


class ct_ui_weekly_payable(Variable):
    """Connecticut UI benefit payable for one week, before the dependency
    allowance. A totally unemployed claimant receives the full total
    unemployment benefit rate (Conn. Gen. Stat. § 31-228). A partially
    unemployed claimant receives that rate reduced by two-thirds of the week's
    remuneration, the remuneration rounded to the nearest whole dollar and the
    two-thirds rounded to the next higher whole dollar (§ 31-229). A claimant
    is partially unemployed only when the week's remuneration is less than one
    and one-half times the rate, rounded to the next higher dollar; at or
    above that limit no benefit is payable for the week.
    """

    value_type = float
    entity = Person
    label = "Connecticut UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ct_ui_monetarily_eligible"
    reference = ("https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-229",)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dol.unemployment_insurance.partial
        weekly_benefit_amount = person("ct_ui_weekly_benefit_amount", period)
        earnings = max_(person("ct_ui_gross_weekly_earnings", period), 0)
        # Earnings limit: one and one-half times the rate, rounded up to the
        # next dollar.
        earnings_limit = np.ceil(p.earnings_limit_multiple * weekly_benefit_amount)
        # Remuneration rounded to the nearest whole dollar, halves up.
        rounded_earnings = np.floor(earnings + 0.5)
        # Two-thirds of that, rounded up to the next whole dollar. Rounding to
        # cents first removes floating-point error, so two-thirds of $225 is
        # $150 rather than $151.
        reduction = np.ceil(np.round(p.reduction_rate * rounded_earnings, 2))
        reduced_benefit = max_(weekly_benefit_amount - reduction, 0)
        return where(earnings < earnings_limit, reduced_benefit, 0)
