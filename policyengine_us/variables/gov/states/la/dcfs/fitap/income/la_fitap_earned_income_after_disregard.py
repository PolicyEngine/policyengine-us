from policyengine_us.model_api import *


class la_fitap_earned_income_after_disregard(Variable):
    value_type = float
    entity = Person
    label = "Louisiana FITAP earned income after disregard"
    unit = USD
    definition_period = MONTH
    reference = "https://www.doa.la.gov/media/oq1j3hys/67.docx"
    defined_for = StateCode.LA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.la.dcfs.fitap.income.deductions
        gross_earned = person("tanf_gross_earned_income", period)

        after_standard = max_(gross_earned - p.standard, 0)
        months_used = person("la_fitap_earned_income_disregard_months_used", period)
        time_limited = where(months_used < p.time_limited_months, p.time_limited, 0)
        return max_(after_standard - time_limited, 0)
