from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    deemed_income,
    yearly,
)


class nj_wfnj_deemed_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Jersey WFNJ unearned income deemed from parents and spouses outside the assistance unit"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        # N.J.A.C. 10:90-3.12(a) and (d), 10:90-3.16(b)
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=109",
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=119",
    )

    documentation = """
    Parents and spouses are left out of the unit for their immigration status or
    because they receive SSI. The rule for immigration-ineligible parents uses
    the calculation in 10:90-3.16(b). The model uses it for spouses and SSI
    recipients too. SSI itself doesn't count. For SSI recipients, the entries
    have to show that they are the parent (nj_wfnj_family_settled). Entered child
    support and alimony count as paid outside the household.
    """

    def formula(spm_unit, period, parameters):
        earned = spm_unit.members("nj_wfnj_countable_earned_income_person", period)
        earned = yearly(earned, 4)
        return deemed_income(spm_unit, period, parameters, earned) / MONTHS_IN_YEAR
