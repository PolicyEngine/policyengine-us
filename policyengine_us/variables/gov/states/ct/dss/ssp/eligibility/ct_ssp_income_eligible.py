from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ct.dss.ssp._whole_cents import (
    GROSS_INCOME_TOLERANCE,
    whole_cents,
)


class ct_ssp_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Connecticut SSP income eligible"
    definition_period = MONTH
    defined_for = StateCode.CT
    reference = (
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm5---treatment-of-income-income-eligibility/5520_10.doc",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ct.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dss.ssp.eligibility
        ssi_fbr = parameters(period).gov.ssa.ssi.amount.individual

        # UPM 5520.10 A: gross income cannot exceed 300% of the SSI benefit rate.
        gross_income = person("ct_ssp_gross_income", period)
        income_cap = ssi_fbr * p.income_cap_rate
        countable_income = person("ct_ssp_countable_income", period)
        need_standard = person("ct_ssp_need_standard", period)

        # UPM 5520.10 B.3: "If the amount of applied income equals or exceeds the
        # amount of needs, there is no eligibility". Gross income may
        # equal its limit (A.4). Compare whole cents, so storage error does not
        # break a tie.
        within_gross_limit = whole_cents(
            gross_income, GROSS_INCOME_TOLERANCE
        ) <= whole_cents(income_cap, GROSS_INCOME_TOLERANCE)
        return within_gross_limit & (
            whole_cents(countable_income) < whole_cents(need_standard)
        )
