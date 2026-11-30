from policyengine_us.model_api import *


def adult_payment_standard(size, p):
    max_size = p.maximum_need_group_size
    size_capped = min_(max_(size, 1), max_size)
    additional_people = max_(size - max_size, 0)
    base_amount = p.payment_standard.amount[size_capped]
    additional_amount = additional_people * p.payment_standard.additional_person
    return base_amount + additional_amount


class or_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon TANF payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-110-0750",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=268185",
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        size = spm_unit("spm_unit_size", period.this_year)
        return adult_payment_standard(size, p)

    def formula_2020_07_06(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        person = spm_unit.members
        year = period.this_year
        # Use the SPM unit as the starting group and apply the citizenship screen.
        meets_citizenship = person("is_citizen_or_legal_immigrant", year)
        excluded_members = spm_unit.sum(~meets_citizenship).astype(int)
        benefit_group_size = spm_unit("spm_unit_size", year) - excluded_members
        has_adult = spm_unit.any(meets_citizenship & person("is_adult", year))

        household_size = spm_unit.household("household_size", year)
        # The child-only table ends with the 9+ benefit group and 10+ household.
        max_size = p.maximum_need_group_size
        child_group_row = min_(max_(benefit_group_size, 1), max_size - 1)
        household_column = min_(max_(household_size, 2), max_size)
        child_only_amount = p.payment_standard.child_only_amount[child_group_row][
            household_column
        ]

        amount = where(
            has_adult,
            adult_payment_standard(benefit_group_size, p),
            where(household_size >= 2, child_only_amount, 0),
        )
        return where(benefit_group_size > 0, amount, 0)
