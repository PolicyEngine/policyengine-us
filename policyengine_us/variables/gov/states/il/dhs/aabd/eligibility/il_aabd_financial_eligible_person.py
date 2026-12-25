from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class il_aabd_financial_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Illinois Aid to the Aged, Blind or Disabled (AABD) eligible person due to financial criteria"
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=56693",
        "https://www.dhs.state.il.us/page.aspx?item=15961",
    )

    def formula(person, period, parameters):
        asset_eligible = person.spm_unit("il_aabd_asset_value_eligible", period)
        total_needs = person("il_aabd_need_standard_person", period)
        own_income = person("il_aabd_countable_income", period)
        budgeted_income = person("il_aabd_budgeted_income", period)
        # Compare the grant in cents so float32 subtraction cannot deny $1.
        shortfall = total_needs - budgeted_income
        receives_diversion = budgeted_income > own_income
        income_eligible = where(
            receives_diversion, round_(shortfall, 2) >= 1, shortfall >= 0
        )

        # An applicant who diverts excess to a spouse eligible for a grant
        # qualifies for a zero-grant case.
        spouse_index = _ssi_spouse_index(person, period.this_year)
        spouse = max_(spouse_index, 0)
        zero_grant_eligible = (
            (spouse_index >= 0)
            & (shortfall < 0)
            & receives_diversion[spouse]
            & income_eligible[spouse]
            & asset_eligible[spouse]
        )
        return asset_eligible & (income_eligible | zero_grant_eligible)
