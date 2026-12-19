from policyengine_us.model_api import *


class sd_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Dakota TANF payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A05%3A03.html",
        "https://sdlegislature.gov/api/Rules/Archived/14010.pdf#page=1",
        "https://sdlegislature.gov/api/Rules/Archived/15107.pdf#page=1",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A05%3A05.html",
    )
    defined_for = StateCode.SD

    def formula(spm_unit, period, parameters):
        # The former agency-placement schedule applied before its 2025 repeal.
        return _standard(spm_unit, period, parameters, exclude_foster_care=True)

    def formula_2025_08_04(spm_unit, period, parameters):
        return _standard(spm_unit, period, parameters, exclude_foster_care=False)


def _standard(spm_unit, period, parameters, *, exclude_foster_care):
    person = spm_unit.members
    member = person("sd_tanf_is_assistance_unit_member", period)
    parent = person("sd_tanf_parent_of_dependent_child", period)
    child = person("sd_tanf_dependent_child", period) & member
    child_only = spm_unit.any(child) & ~spm_unit.any(parent)
    if exclude_foster_care:
        child_only &= ~spm_unit.any(child & person("is_in_foster_care", period))

    # An explicit size can represent a larger unit in schedule calculations.
    size = spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(~member)
    p = parameters(period).gov.states.sd.dss.tanf.payment_standard
    base_size = np.clip(size, 1, p.max_table_size).astype(int)
    is_shared = spm_unit("sd_tanf_is_shared_living", period)
    parent_amount = where(
        is_shared, p.shared_living[base_size], p.independent_living[base_size]
    )
    amount = where(child_only, p.child_only[base_size], parent_amount)
    increment = p.additional_person_increment * max_(size - p.max_table_size, 0)
    return where(size > 0, amount + increment, 0)
