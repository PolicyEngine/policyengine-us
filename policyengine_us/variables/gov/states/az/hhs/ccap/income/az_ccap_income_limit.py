from policyengine_us.model_api import *


def excluded_foster_children(spm_unit, period):
    # R6-5-4914(D)(13): exclude foster children from the application for
    # the parent's own children. We cannot identify relative placements.
    return spm_unit.members("is_in_foster_care", period)


def capped_family_size(spm_unit, period, p):
    size = spm_unit("spm_unit_size", period.this_year)
    excluded = spm_unit.sum(excluded_foster_children(spm_unit, period)).astype(int)
    return clip(size - excluded, 1, p.max_family_size)


class az_ccap_income_limit(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Arizona Child Care Assistance Program income limit"
    definition_period = MONTH
    defined_for = StateCode.AZ
    reference = (
        "https://des.az.gov/sites/default/files/dl/CCA-0229AFY26.pdf#page=1",
        # PDF pages 30-31
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=30",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.az.hhs.ccap.income
        capped_size = capped_family_size(spm_unit, period, p)
        enrolled = spm_unit("az_ccap_enrolled", period)
        return where(
            enrolled,
            p.threshold.level_7[capped_size],
            p.threshold.level_6[capped_size],
        )
