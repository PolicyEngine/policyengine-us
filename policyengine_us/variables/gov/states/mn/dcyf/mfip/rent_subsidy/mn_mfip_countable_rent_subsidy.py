from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip._grant import (
    has_member_outside_grant,
    payable_grant,
)


class mn_mfip_countable_rent_subsidy(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP countable rent subsidy"
    documentation = (
        "The part of a federal rent subsidy that MFIP counts as unearned income "
        "against the cash part of the grant: $50 a month, or the whole subsidy if "
        "it is less. It counts only where the snap variable holds the food part "
        "of the family's grant. Without the food part the family already gets "
        "less than the law gives. It doesn't count either until an entry shows "
        "whether the family is exempt (mn_mfip_rent_subsidy_unclear)."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.31#stat.142G.31.6",
        # Section 0017.15.99
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-086994.pdf#page=535",
    )
    defined_for = "mn_mfip_eligible"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        # An entered tanf amount is the cash that the family gets.
        if has_input_for_period(spm_unit.simulation, "tanf", year):
            return 0
        applies = (
            spm_unit("mn_mfip_has_rent_subsidy", year)
            & ~spm_unit("mn_mfip_rent_subsidy_exempt", year)
            & ~spm_unit("mn_mfip_rent_subsidy_unclear", year)
        )
        # Cash aid makes a family eligible for SNAP. The exception is a family in
        # which nobody has an immigration status that SNAP covers.
        person = spm_unit.members
        gets_food = (
            spm_unit("takes_up_snap_if_eligible", year)
            & (payable_grant(spm_unit, period, parameters) > 0)
            & ~has_member_outside_grant(spm_unit, period, parameters)
            & spm_unit.any(person("is_snap_immigration_status_eligible", period))
        )
        p = parameters(period).gov.states.mn.dcyf.mfip.rent_subsidy
        # A voucher or public housing can be entered without its value.
        subsidy = spm_unit("mn_mfip_calculated_rent_subsidy", year) / MONTHS_IN_YEAR
        countable = where(subsidy > 0, min_(subsidy, p.amount), p.amount)
        return applies * gets_food * countable
