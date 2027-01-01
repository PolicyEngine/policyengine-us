from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    supplied_budget_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._ssi_monthly_spousal_deeming import (
    ssi_spouse_deemed_earned_income,
)


class ct_ssp_spouse_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Connecticut SSP earned income deemed from a spouse"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CT
    reference = (
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm5---treatment-of-income-income-eligibility/5020_70.doc",
    )

    def formula(person, period, parameters):
        supplied = supplied_budget_value(
            person,
            period,
            "ssi_earned_income_deemed_from_ineligible_spouse_monthly",
            "ssi_earned_income_deemed_from_ineligible_spouse",
        )
        if supplied is not None:
            return supplied

        # UPM 5020.70 C.3 uses the deemor's own earnings after business costs.
        return ssi_spouse_deemed_earned_income(
            person,
            period,
            parameters,
            earned_income=person("ct_ssp_own_earned_income", period),
        )
