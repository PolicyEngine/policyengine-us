from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)


class fl_oss(Variable):
    value_type = float
    entity = Person
    label = "Florida Optional State Supplementation"
    unit = USD
    definition_period = MONTH
    defined_for = "fl_oss_eligible"
    reference = (
        "https://www.flsenate.gov/Laws/Statutes/2017/409.212",
        "https://www.flsenate.gov/Laws/Statutes/2026/409.212",
        "https://ffic.myflfamilies.com/manual/1830.pdf#page=41",
        "https://www.flrules.org/gateway/RuleNo.asp?title=PUBLIC%20ASSISTANCE&ID=65A-2.036",
        "https://web.archive.org/web/20251030232040/https://www.myflfamilies.com/sites/default/files/2025-05/Appendix%20A-12%20-%20State%20Funded%20Programs%20Eligibility%20Standards.pdf",
        "https://web.archive.org/web/20160909234506id_/http://www.dcf.state.fl.us/programs/access/docs/esspolicymanual/2400.pdf#page=49",
        "https://ffic.myflfamilies.com/manual/2400.pdf#page=48",
        "https://web.archive.org/web/20151223225959id_/http://www.dcf.state.fl.us/programs/access/docs/esspolicymanual/2600.pdf#page=57",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=57",
        "https://web.archive.org/web/20151223225959id_/http://www.dcf.state.fl.us/programs/access/docs/esspolicymanual/2600.pdf#page=64",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=64",
    )
    documentation = """
    Optional State Supplementation payment.

    DCF sections 2640.0131.01 through 2640.0131.05 test income before
    allocating part of the resident's income to dependents in the community.
    The payment covers the provider rate and personal needs allowance less
    income remaining after this allocation, up to the Appendix A-12 maximum.
    For a partial placement month, sections 2640.0312 and 2640.0313 use the
    daily payment in cents and include the admission day.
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
        allocation = person("fl_oss_dependent_allocation", period)
        # Section 409.212(5) and DCF 1840.1302 prohibit replacing SSI
        # lost to a qualifying facility contribution. Restore it only in
        # the payment budget, keeping actual income for eligibility.
        lost_ssi = max_(person("fl_oss_contribution_ssi_reduction", period), 0)
        couple = person("fl_oss_couple_rate_applies", period)
        lost_ssi = where(
            couple, _ssi_couple_total(person, period.this_year, lost_ssi) / 2, lost_ssi
        )
        deficit = total_needs - (countable_income - allocation + lost_ssi)
        payment = min_(max_(deficit, 0), max_oss)
        days = person("fl_oss_partial_month_days", period)
        partial = (days > 0) & (days < period.days)
        # DCF 2640.0313 first converts $58.40 / 31 to $1.88, then
        # multiplies by 27. Use the cent rounding rule in 2440.0600.
        # Start with whole monthly cents before dividing so
        # float32 noise does not change half-cent ties in the daily rate.
        monthly_cents = np.rint(payment.astype(np.float64) * 100)
        daily_cents = np.floor(monthly_cents / period.days + 0.5)
        return where(partial, daily_cents * days / 100, payment)
