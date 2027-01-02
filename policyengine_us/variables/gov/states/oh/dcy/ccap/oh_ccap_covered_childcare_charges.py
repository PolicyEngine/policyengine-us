from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)


def covered_childcare_charge(person, period):
    """The month's charge entered for each child whom Ohio pays for."""
    # A pooled bill doesn't say which provider charges what, and a child
    # without a rate has no authorized care.
    itemized = reports_childcare_charge(person, period.this_year)
    has_rate = person("oh_ccap_rate_with_addons", period) > 0
    charge = person("pre_subsidy_childcare_expenses", period)
    return where(itemized & has_rate, charge, 0)


class oh_ccap_covered_childcare_charges(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = "oh_ccap_eligible"
    label = "Ohio publicly funded child care charges entered child by child"
    documentation = (
        "The charges oh_ccap_charges_above_rate comes out of. A child whom "
        "Ohio pays nothing for and a bill for all children together aren't "
        "among them."
    )
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5180:6-1-10"

    def formula(spm_unit, period, parameters):
        return spm_unit.sum(covered_childcare_charge(spm_unit.members, period))
