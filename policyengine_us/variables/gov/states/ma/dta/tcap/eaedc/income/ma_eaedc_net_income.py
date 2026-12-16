from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class ma_eaedc_net_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC net income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        # PDF pages 56, 61
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=56",
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/%21SSL%21/WebHelp/EAEDC/Financial_Req/Inc_Deemed.htm",
    )

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit,
            period,
            ["ma_tcap_gross_unearned_income", "ma_eaedc_countable_earned_income"],
        )

    def formula_2025_04_01(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ma_eaedc_assistance_unit_member", period)
        spouse = _ssi_spouse_index(person, period.this_year)
        spouse_row = max_(spouse, 0)
        unit_id = spm_unit.members_entity_id
        cash_assistance_only = person("ma_eaedc_only_dta_cash_assistance", period)
        deem_from_spouse = (
            ~member
            & (spouse >= 0)
            & member[spouse_row]
            & (unit_id == unit_id[spouse_row])
            & ~cash_assistance_only
        )

        unearned = person("ma_tcap_gross_unearned_income", period)
        gross_earnings = person("ma_tcap_gross_earned_income", period)
        work_expenses = person("ma_tafdc_work_related_expense_deduction", period)
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.standard_assistance.amount
        already_counted = person(
            "ma_eaedc_income_counted_for_dta_cash_assistance", period
        )
        spouse_income = max_(gross_earnings - work_expenses, 0) + unearned
        deemed = max_(spouse_income - max_(already_counted, 0) - p.base.H, 0)
        countable_unearned = where(member, unearned, where(deem_from_spouse, deemed, 0))
        earned = spm_unit("ma_eaedc_countable_earned_income", period)
        return earned + spm_unit.sum(countable_unearned)
