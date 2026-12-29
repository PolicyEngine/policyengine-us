from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    child_rule,
    caregiver_matches,
    children_in_care,
)


class dc_ccsp_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for DC Child Care Subsidy Program (CCSP)"
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=8"

    def formula(spm_unit, period, parameters):
        return spm_unit.any(spm_unit.members("dc_ccsp_payable_child", period))


class dc_ccsp_payable_child(Variable):
    value_type = bool
    entity = Person
    label = "Child meeting all DC child care subsidy tests"
    definition_period = MONTH
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        spm_unit = person.spm_unit
        eligible_child = children_in_care(person, period)
        asset_eligible = spm_unit("dc_ccsp_asset_eligible", period)
        income_eligible = spm_unit("dc_ccsp_income_eligible", period)
        income_test_waived = child_rule(
            person,
            period,
            "dc_ccsp_income_test_waived",
            "dc_ccsp_child_income_test_waived",
        )
        qualified_activity_or_need_eligible = child_rule(
            person,
            period,
            "dc_ccsp_qualified_activity_or_need_eligible",
            "dc_ccsp_child_activity_or_need",
        )
        return (
            eligible_child
            & asset_eligible
            & (income_eligible | income_test_waived)
            & qualified_activity_or_need_eligible
        )


def payment_children(person, period):
    # Preserve direct unit overrides and the original fee order for families
    # whose children cannot be assigned to individual caregivers.
    simulation = person.simulation
    if period in simulation.get_holder("dc_ccsp_eligible").get_input_periods(
        simulation.branch_name
    ):
        return person("dc_ccsp_eligible_child", period)
    child = person("dc_ccsp_payable_child", period)
    settled, _ = caregiver_matches(person, period, child)
    return where(
        settled,
        child,
        person("dc_ccsp_eligible_child", period),
    )
