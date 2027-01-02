from policyengine_us.model_api import *


class va_ag(Variable):
    value_type = float
    entity = Person
    label = "Virginia Auxiliary Grant"
    definition_period = MONTH
    unit = USD
    defined_for = "va_ag_eligible"
    reference = (
        "https://law.lis.virginia.gov/vacode/title51.5/chapter14/section51.5-160/",
        "https://law.lis.virginia.gov/admincode/title22/agency30/chapter80/section50/",
        # PDF pages 519-520, 522, 524
        "https://townhall.virginia.gov/l/GetFile.cfm?File=C:%5CTownHall%5Cdocroot%5CGuidanceDocs%5C262%5CGDoc_DARS_5346_v2.pdf#page=519",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.va.dars.ag
        rate = person("va_ag_care_rate", period)
        days = person("va_ag_partial_month_days", period)
        partial_month = (days > 0) & (days < period.days)
        # Recover input cents before proration so float storage cannot move
        # a half-dollar tie. Keep the divisor until the final dollar rounding.
        rate_cents = np.rint(rate.astype(np.float64) * 100).astype(np.int64)
        allowance_cents = np.rint(np.float64(p.personal_needs_allowance) * 100).astype(
            np.int64
        )
        income = person("va_ag_countable_income", period)
        income_cents = np.rint(income.astype(np.float64) * 100).astype(np.int64)
        denom = int(round(p.proration_days))
        care_scaled = where(
            partial_month, rate_cents * days.astype(np.int64), rate_cents * denom
        )
        need_scaled = care_scaled + allowance_cents * denom
        deficiency_scaled = np.maximum(need_scaled - income_cents * denom, 0)
        return ((deficiency_scaled + 50 * denom) // (100 * denom)).astype(np.float32)
