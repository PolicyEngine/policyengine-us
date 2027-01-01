from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.adc.income.ne_adc_countable_income import (
    _unit_unearned_income,
)


class ne_adc_calculated_grant(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nebraska ADC calculated grant before issuance"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://dhhs.ne.gov/Documents/Title-468-Complete.pdf#page=112",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/468%20NAC%203%20%2808-29-2022%29.pdf",
    )
    defined_for = "ne_adc_eligible"

    def formula(spm_unit, period, parameters):
        return _grant_after_unearned_income(spm_unit, period, parameters)

    def formula_2015_07_01(spm_unit, period, parameters):
        grant = _grant_after_unearned_income(spm_unit, period, parameters)
        need_standard = spm_unit("ne_adc_need_standard", period)
        nearest_dollar = np.rint(grant)
        # Subtracting budget amounts can leave an exact dollar just below
        # its boundary. Allow two float32 steps at the scale of the budget.
        tolerance = 2 * np.spacing(max_(need_standard, grant).astype(np.float32))
        grant = where(
            (nearest_dollar > 0) & (abs(grant - nearest_dollar) <= tolerance),
            nearest_dollar,
            grant,
        )
        if period.start < (2022, 9, 1):
            return grant
        # 468 NAC 3-003.01 and 3-003.03. Assigned support can close the
        # case, but it may belong to an excluded child receiving SSI.
        person = spm_unit.members
        receives_ssi = person("ssi", period) > 0
        child_on_ssi = spm_unit.any(receives_ssi & person("is_child", period.this_year))
        caretaker = person("ne_adc_caretaker", period.this_year)
        support = spm_unit.sum(
            where(receives_ssi & caretaker, person("child_support_received", period), 0)
        )
        return where(~child_on_ssi & (support > np.floor(grant)), 0, grant)


def _grant_after_unearned_income(spm_unit, period, parameters):
    maximum_benefit = spm_unit("ne_adc_maximum_benefit", period)
    unearned = _unit_unearned_income(spm_unit, period, parameters)
    return min_(max_(maximum_benefit - unearned, 0), maximum_benefit)
