from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dhs.tanf.income.earned.mt_tanf_farm_and_partnership_profit import (
    is_clear_member,
)


class mt_tanf_disability_pay(Variable):
    value_type = float
    entity = Person
    label = "Montana TANF disability pay"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Montana counts disability pay as unearned income and treats a "
        "negative amount as zero. Only related minors, the tax head and the "
        "spouse contribute this income, and only in a home with one return "
        "where nobody else could be a child's parent. If the spouse is at "
        "least 12 years younger than the head, disability pay stays out "
        "for the whole home."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.103",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.208",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.402",
        # PDF pages 7, 9
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF501.12.23.pdf#page=7",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        pay = max_(person("disability_benefits", period), 0)
        if not np.any(pay > 0):
            return pay
        return where(is_clear_member(person, period), pay, 0)
