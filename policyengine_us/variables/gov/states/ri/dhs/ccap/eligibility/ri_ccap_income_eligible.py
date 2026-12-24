from policyengine_us.model_api import *


class ri_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Rhode Island CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.RI
    reference = "https://rules.sos.ri.gov/regulations/part/218-20-00-4#4.6.1"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ri.dhs.ccap.income.fpl_rate
        countable_income = spm_unit("ri_ccap_countable_income", period).astype(float)
        # Work from the annual guideline in double precision. A stored monthly
        # guideline is rounded, which can put the limit just below its true value.
        annual_fpg = spm_unit("spm_unit_fpg", period.this_year).astype(float)
        enrolled = spm_unit("ri_ccap_enrolled", period)
        rate = where(enrolled, p.transitional, p.initial_eligibility)
        monthly_limit = annual_fpg * rate / MONTHS_IN_YEAR
        # Income is stored in single precision, so an excess of less than half
        # a cent counts as none. Rounding to a tenth of a cent keeps an excess
        # of exactly half a cent from slipping under that line.
        excess = np.round(countable_income - monthly_limit, 3)
        return excess < 0.005
