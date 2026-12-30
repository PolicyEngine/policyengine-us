from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def _meets_payment_minimum(person, period, parameters, needs, shortfall, diversion):
    payment = parameters(period).gov.states.il.dhs.aabd.payment
    setting = person("medicaid_ltss_setting", period)
    facility = (
        person("is_in_medicaid_facility", period)
        | (setting == setting.possible_values.INSTITUTIONAL)
        | person("il_aabd_county_sheltered_care", period)
    )
    minimum = payment.minimum_payment
    if diversion.any():
        minimum = where(diversion, payment.diversion_minimum, minimum)
    # Allow for float32 storage of the need, transfer and budget without
    # rounding a shortfall up by even one annual cent.
    steps = 4 * np.spacing(needs.astype(np.float32))
    storage_error = min_(steps, 0.005 / MONTHS_IN_YEAR)
    community = where(minimum > 0, minimum - shortfall <= storage_error, shortfall >= 0)
    return where(facility, shortfall > 0, community)


class il_aabd_financial_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Illinois Aid to the Aged, Blind or Disabled (AABD) eligible person due to financial criteria"
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=56693",
        "https://www.dhs.state.il.us/page.aspx?item=15961",
        "https://www.dhs.state.il.us/page.aspx?item=56700",
    )

    def formula(person, period, parameters):
        asset_eligible = person.spm_unit("il_aabd_asset_value_eligible", period)
        total_needs = person("il_aabd_need_standard_person", period)
        own_income = person("il_aabd_countable_income", period)
        budgeted_income = person("il_aabd_budgeted_income", period)
        shortfall = total_needs.astype(np.float64) - budgeted_income
        receives_diversion = budgeted_income > own_income
        income_eligible = _meets_payment_minimum(
            person, period, parameters, total_needs, shortfall, receives_diversion
        )
        # The community payment minimum applies to cash applicants. Keep
        # the separate means test for people excluded by the status rules,
        # including dependents whose need and income are both zero.
        cash_status = person("il_aabd_cash_status_eligible_person", period)
        income_eligible = where(
            cash_status | receives_diversion, income_eligible, shortfall >= 0
        )
        if not receives_diversion.any():
            return asset_eligible & income_eligible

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
            & cash_status[spouse]
        )
        return asset_eligible & (income_eligible | zero_grant_eligible)
