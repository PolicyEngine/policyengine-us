from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    deemed_income,
)


class nj_wfnj_deemed_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Jersey WFNJ unearned income deemed from immigration-ineligible parents and spouses"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=119"  # N.J.A.C. 10:90-3.16(b)

    documentation = """
    The rule names parents and spouses. The calculation in 10:90-3.16(b) was read
    for parents, and the model uses it for spouses too. Entered child support
    and alimony count as paid outside the household.
    """

    def formula(spm_unit, period, parameters):
        earned = spm_unit.members("nj_wfnj_countable_earned_income_person", period)
        return deemed_income(spm_unit, period, earned)
