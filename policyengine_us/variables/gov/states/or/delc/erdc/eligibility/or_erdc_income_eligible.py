from policyengine_us.model_api import *
from importlib import import_module
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg

annual_countable_cents = import_module(
    "policyengine_us.variables.gov.states.or.delc.erdc.income.or_erdc_countable_income"
).annual_countable_cents


class or_erdc_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Eligible for Oregon ERDC based on income"
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0050"
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].delc.erdc
        expanded_child_welfare = spm_unit(
            "or_erdc_expanded_child_welfare_eligible", period
        )
        size = spm_unit("or_erdc_filing_group_size", period)
        capped_size = clip(size, 2, p.max_group_size)
        state_group = spm_unit.household("state_group_str", period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        month = period.start.month
        update_month = p.income.limit_update_month or month
        months_since_update = (month - update_month) % MONTHS_IN_YEAR
        limit_date = period.first_month.start.offset(-months_since_update, MONTH)
        monthly_fpg = (
            fpg(capped_size, state_group, limit_date, parameters) / MONTHS_IN_YEAR
        )
        monthly_smi = smi(capped_size, state, limit_date, parameters) / MONTHS_IN_YEAR
        person = spm_unit.members
        enrolled = spm_unit.any(
            person("or_erdc_filing_group_member", period)
            & person("is_enrolled_in_ccdf", period.this_year)
        )
        initial_limit = np.ceil(monthly_fpg * p.income.fpl_rate.initial)
        ongoing_limit = max_(
            np.ceil(monthly_fpg * p.income.fpl_rate.ongoing),
            np.ceil(monthly_smi * p.income.smi_rate.ongoing),
        )
        published_limits = getattr(
            p.income, "published_ongoing_limits", [0] * (p.max_group_size - 1)
        )
        published_limit = np.asarray(published_limits)[capped_size - 2]
        ongoing_limit = where(published_limit > 0, published_limit, ongoing_limit)
        limit = where(enrolled, ongoing_limit, initial_limit)
        if period.start < (2026, 3, 1):
            return expanded_child_welfare | (
                spm_unit("or_erdc_countable_income", period) < limit
            )
        income = annual_countable_cents(spm_unit, period, p.income.countable_income)
        return expanded_child_welfare | (income < limit * MONTHS_IN_YEAR * 100)
