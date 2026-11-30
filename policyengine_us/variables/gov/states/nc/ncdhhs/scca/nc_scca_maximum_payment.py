from policyengine_us.model_api import *


class nc_scca_maximum_payment(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Carolina Subsidized Child Care Assistance Program maximum payment"
    unit = USD
    definition_period = MONTH
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=23"
    defined_for = "nc_scca_entry_eligible"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        market_rate = person("nc_scca_market_rate", period)
        child_need = person("nc_scca_child_need_eligible", period)
        family_need = person.spm_unit("nc_scca_caretaker_need_eligible", period)
        other_need = person.spm_unit("meets_ccdf_activity_test", period.this_year)
        # A direct need or entry input can still authorize care when no
        # child-specific route applies.
        child_route = person.spm_unit.any(child_need)
        covered = family_need | other_need | ~child_route | child_need
        cps = person("nc_scca_cps_eligible", period)
        cps_rate = spm_unit.sum(market_rate * covered * cps)
        ordinary_rate = spm_unit.sum(market_rate * covered * ~cps)
        parent_fee = spm_unit("nc_scca_parent_fee", period)
        return cps_rate + max_(ordinary_rate - parent_fee, 0)
