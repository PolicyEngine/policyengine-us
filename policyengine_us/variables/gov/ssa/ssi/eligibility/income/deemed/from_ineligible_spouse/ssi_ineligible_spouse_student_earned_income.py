from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._spouse_income_after_support import (
    ineligible_spouse_income_after_support,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class ssi_ineligible_spouse_student_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Ineligible spouse's student earnings, less the support the spouse pays"
    unit = USD
    definition_period = MONTH
    documentation = "Zero without an ineligible spouse who is a working student."
    reference = "https://secure.ssa.gov/poms.nsf/lnx/0500820510"

    def formula(person, period, parameters):
        spouse = np.maximum(_ssi_spouse_index(person, period), 0)
        student_earned = person("ssi_student_earned_income", period)[spouse]
        # Zero without an ineligible spouse.
        earned_after_support = ineligible_spouse_income_after_support(person, period)[1]
        return min_(student_earned, earned_after_support)
