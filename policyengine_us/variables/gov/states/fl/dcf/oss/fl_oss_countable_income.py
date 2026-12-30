from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)


class fl_oss_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Florida OSS countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://www.flrules.org/gateway/RuleNo.asp?title=PUBLIC%20ASSISTANCE&ID=65A-2.035",
        "https://www.flsenate.gov/Laws/Statutes/2017/409.212",
        "https://www.flsenate.gov/Laws/Statutes/2026/409.212",
        # Sections 1840.0118, 1840.0820 and 1840.1302 on PDF pages 17, 27 and 41.
        "https://ffic.myflfamilies.com/manual/1830.pdf#page=17",
        "https://ffic.myflfamilies.com/manual/2400.pdf#page=42",
        "https://web.archive.org/web/20160909234506id_/http://www.dcf.state.fl.us/programs/access/docs/esspolicymanual/2400.pdf#page=43",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=64",
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=43",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=60",
        "https://web.archive.org/web/20151223225959id_/http://www.dcf.state.fl.us/programs/access/docs/esspolicymanual/2600.pdf#page=60",
    )

    def formula(person, period, parameters):
        # §§1840.0820, 2240.0614 and 2640.0211 count SSI payments but
        # exclude amounts deemed from an ineligible spouse or parent.
        earned = person("ssi_earned_income", period)
        unearned = person("ssi_unearned_income", period) + person("ssi", period)
        # Section 409.212(4)-(5) and DCF 1840.1302 set the ceiling.
        # Above it, section 1840.0118 counts the entire vendor payment.
        # Compare cents per resident before pooling the couple budget.
        p = parameters(period).gov.states.fl.dcf.oss
        contribution = person("fl_oss_facility_contribution", period)
        rate = person("fl_oss_provider_rate", period)
        limit = rate * p.facility_contribution_multiple
        over_limit = np.rint(contribution * 100) > np.rint(limit * 100)
        unearned = unearned + where(over_limit, contribution, 0)
        couple = person("fl_oss_couple_rate_applies", period)
        earned = where(
            couple, _ssi_couple_total(person, period.this_year, earned), earned
        )
        unearned = where(
            couple, _ssi_couple_total(person, period.this_year, unearned), unearned
        )
        # §§2440.0321–0322 apply one earned income disregard to the
        # budget and omit OSS from the standard income disregard.
        countable = _apply_ssi_exclusions_monthly(
            earned, unearned, parameters, period, general_exclusion=0
        )
        return where(couple, countable / 2, countable)
