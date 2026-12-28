from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_provider_type import (
    NEChildCareSubsidyProviderType,
)


class ne_child_care_subsidy(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Nebraska Child Care Subsidy"
    definition_period = MONTH
    reference = (
        "https://dhhs.ne.gov/Documents/CC-Subsidy-Provider-Booklet.pdf#page=28",
        "https://dhhs.ne.gov/Child%20Care%20Documents/ACF-118%20CCDF%20FFY%202025-2027%20For%20Nebraska%20-%20APPROVED.pdf#page=52",
        # PDF pages 3, 9-10, 21-23
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=3",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=10",
        "https://dhhs.ne.gov/Guidance%20Docs/Title%20392%20-%20Child%20Care%20Subsidy.pdf#page=9",
    )
    defined_for = "ne_child_care_subsidy_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.child_care_subsidy
        person = spm_unit.members
        charge = person("ne_child_care_subsidy_covered_charge", period)
        family_fee = spm_unit("ne_child_care_subsidy_family_fee", period)
        if not p.in_home_hourly_rate_in_effect:
            childcare_expenses = spm_unit.sum(charge)
            return max_(childcare_expenses - family_fee, 0)
        state_maximum = person("ne_child_care_subsidy_maximum_provider_rate", period)

        def cap(charge, maximum):
            # When the rate matrix prices nothing (the care schedule is
            # unreported, the general survey and microdata case), the
            # reimbursement falls back to the charge.
            return where(maximum > 0, min_(maximum, charge), charge)

        provider = person("ne_child_care_subsidy_provider_type", period)
        in_home = provider == NEChildCareSubsidyProviderType.LICENSE_EXEMPT_IN_HOME
        out_of_home_charge = charge
        if p.provider_rate_model_in_effect:
            out_of_home_charge = cap(charge, state_maximum)
        out_of_home = spm_unit.sum(out_of_home_charge * ~in_home)
        # One in-home provider serves the family (392 NAC 4-003(C)), so the
        # charges for all the children share one maximum.
        # Even a child with free care shares the provider maximum.
        at_home = (
            in_home
            & person("ne_child_care_subsidy_eligible_child", period)
            & person("ne_child_care_subsidy_in_care", period)
            & person("ne_child_care_subsidy_in_home_care_allowed", period)
        )
        in_home_payment = cap(
            spm_unit.sum(charge * in_home),
            spm_unit.sum(state_maximum * at_home),
        )
        reimbursement = out_of_home + in_home_payment
        return max_(reimbursement - family_fee, 0)
