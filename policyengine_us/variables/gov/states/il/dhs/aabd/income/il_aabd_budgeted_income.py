from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class il_aabd_budgeted_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Illinois AABD income after budgeting a spouse's excess"
    unit = USD
    defined_for = StateCode.IL
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=56693",
        "https://www.dhs.state.il.us/page.aspx?item=56700",
    )

    def formula(person, period, parameters):
        income = person("il_aabd_countable_income", period)
        need = person("il_aabd_need_standard_person", period)
        ssi = person("ssi", period)
        meets_cash_status = person("il_aabd_cash_status_eligible_person", period)
        spouse_index = _ssi_spouse_index(person, period.this_year)
        spouse = np.maximum(spouse_index, 0)
        both_applicants = (
            (spouse_index >= 0) & meets_cash_status & meets_cash_status[spouse]
        )

        # Budget the higher-income spouse's excess, capped at countable non-SSI income.
        excess = min_(max_(income - need, 0), max_(income - ssi, 0))
        diversion = where(
            both_applicants & (income[spouse] >= income), excess[spouse], 0
        )
        return income + diversion
