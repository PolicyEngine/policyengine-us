from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def separate_budget(person, period):
    # 469 NAC 3-004.02(B)(iv)(3). A child-only payee is not a recipient.
    status = person("ne_aabd_separate_assistance_budget", period)
    options = status.possible_values
    spouse = _ssi_spouse_index(person, period)
    unit = person.spm_unit.reference_entity.members_entity_id
    separate = (spouse >= 0) & (unit != unit[np.maximum(spouse, 0)])
    inferred = (status == options.INFER) & separate
    recipient = status == options.RECIPIENT
    if not np.any(inferred):
        return recipient
    return recipient | (inferred & (person.spm_unit("ne_adc", period) > 0))


def spouse_offset(person, period):
    # 469 NAC 3-004.01(A)(i), formerly 3-006.01A. Only income unused
    # by SSI is available. The federal residual already nets support
    # and ineligible child allocations. No state general disregard applies.
    spouse = _ssi_spouse_index(person, period)
    row = np.maximum(spouse, 0)
    unused = (
        (spouse >= 0)
        & person("is_ssi_ineligible_spouse", period.this_year)[row]
        & ~person("is_ssi_spousal_deeming_applies_monthly", period)
        & ~separate_budget(person, period)[row]
    )
    # The historical earned-income disregard schedule is unavailable.
    residual = person(
        "ssi_unearned_income_deemed_from_ineligible_spouse_monthly", period
    )
    va = person("veterans_benefits", period)
    available_va = person("ne_aabd_spouse_countable_va", period)
    excluded = max_(0, va - max_(0, available_va))
    return where(unused, max_(0, residual - excluded[row]), 0)
