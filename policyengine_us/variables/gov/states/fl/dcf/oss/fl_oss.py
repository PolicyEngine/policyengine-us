from policyengine_us.model_api import *


class fl_oss(Variable):
    value_type = float
    entity = Person
    label = "Florida Optional State Supplementation"
    unit = USD
    definition_period = MONTH
    defined_for = "fl_oss_eligible"
    reference = (
        "https://www.flrules.org/gateway/RuleNo.asp?title=PUBLIC%20ASSISTANCE&ID=65A-2.036",
        "https://web.archive.org/web/20251030232040/https://www.myflfamilies.com/sites/default/files/2025-05/Appendix%20A-12%20-%20State%20Funded%20Programs%20Eligibility%20Standards.pdf",
        "https://web.archive.org/web/20160909234506id_/http://www.dcf.state.fl.us/programs/access/docs/esspolicymanual/2400.pdf#page=49",
        "https://ffic.myflfamilies.com/manual/2400.pdf#page=48",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=58",
        "https://web.archive.org/web/20151223225959id_/http://www.dcf.state.fl.us/programs/access/docs/esspolicymanual/2600.pdf#page=64",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=64",
    )
    documentation = """
    Optional State Supplementation payment.

    This implements the DCF ESS Program Policy Manual 2640.0131.04 single-
    individual computation, expressed in the algebraically equivalent
    "recognized cost of care + personal needs allowance - countable income"
    form:

      2640.0131.04 Step 1: available income = gross income - PNA
      2640.0131.04 Step 2: deficit = recognized cost of care - available income
                         = cost of care - (income - PNA)
                         = (cost of care + PNA) - income

    Here fl_oss_provider_rate is the recognized standard for cost of care (the
    provider rate in Appendix A-12) and p.pna is the personal needs allowance,
    so total_needs = provider_rate + PNA and the payment is total_needs -
    fl_oss_countable_income, floored at $0 and capped by the Appendix A-12 Maximum
    OSS Payment (fl_oss_max_oss). The benefit is paid "in dollars and cents"
    (2640.0131.03). For a partial placement month, sections 2640.0312
    and 2640.0313 use the daily payment in cents and include the admission day.

    Sections 2640.0131.02 and 2640.0131.05 also allow an allocation to
    qualifying dependents in the community. The calculation omits this
    allocation because the resident's separate dependent unit and its income
    are unknown. It can understate the benefit in such cases.
    """

    def formula(person, period, parameters):
        p = parameters(period).gov.states.fl.dcf.oss
        # Recognized standard for cost of care (2640.0131.04); the provider rate
        # in Appendix A-12.
        provider_rate = person("fl_oss_provider_rate", period)
        # total_needs = recognized cost of care + personal needs allowance.
        total_needs = provider_rate + p.pna
        countable_income = person("fl_oss_countable_income", period)
        max_oss = person("fl_oss_max_oss", period)
        # Deficit (2640.0131.04 Step 2), floored at $0 and capped by the
        # Appendix A-12 Maximum OSS Payment.
        payment = min_(max_(total_needs - countable_income, 0), max_oss)
        days = person("fl_oss_partial_month_days", period)
        partial = (days > 0) & (days < period.days)
        # DCF 2640.0313 first converts $58.40 / 31 to $1.88, then
        # multiplies by 27. Use the cent rounding rule in 2440.0600.
        # Start with whole monthly cents before dividing so
        # float32 noise does not change half-cent ties in the daily rate.
        monthly_cents = np.rint(payment.astype(np.float64) * 100)
        daily_cents = np.floor(monthly_cents / period.days + 0.5)
        return where(partial, daily_cents * days / 100, payment)
