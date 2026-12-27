from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip._grant import (
    has_member_outside_grant,
    in_assistance_unit,
    is_caregiver,
    mfip_grant,
    unit_is_everybody,
)


class mn_mfip_housing_assistance_grant_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the Minnesota MFIP housing assistance grant"
    documentation = (
        "A family on MFIP gets the housing assistance grant unless only children "
        "are in the grant, or it has a federal rent subsidy without an exemption. "
        "The model sizes the MFIP grant by everybody in the household. So it gives "
        "no housing assistance grant to a family with a member whom MFIP leaves "
        "out, such as an SSI recipient or a foster child, with a second adult who "
        "may not be in the unit, or with adults whom entries show to be relatives, "
        "not parents. An entered tanf amount counts as holding the grant already, "
        "so nobody is eligible for more."
    )
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.32#stat.142G.32.1",
        "https://www.revisor.mn.gov/statutes/cite/142G.01#stat.142G.01.8",
        "https://www.revisor.mn.gov/statutes/cite/142G.11#stat.142G.11.1",
        "https://www.revisor.mn.gov/statutes/cite/142G.16#stat.142G.16.2",
        "https://www.revisor.mn.gov/statutes/cite/142G.17#stat.142G.17.3",
        "https://www.revisor.mn.gov/statutes/cite/142G.31#stat.142G.31.6",
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-072967.pdf#page=6",
    )
    defined_for = "mn_mfip_eligible"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        if has_input_for_period(spm_unit.simulation, "tanf", year):
            return False
        p = parameters(period).gov.states.mn.dcyf.mfip
        # 142G.16, subd. 2: the whole grant must be at least $1.
        grant = mfip_grant(spm_unit, period, parameters).astype(np.float64)
        on_mfip = np.round(grant, 3) >= p.minimum_grant

        # 142G.32, subd. 1(a)(2) and 142G.01, subd. 8: a unit without a caregiver
        # is a child-only case. SSI and Minnesota Supplemental Aid recipients
        # and undocumented members aren't in the unit.
        in_unit = in_assistance_unit(spm_unit, period)
        caregiver = is_caregiver(spm_unit, period, parameters)
        has_caregiver = spm_unit.any(caregiver & in_unit)

        # 142G.32, subd. 1(a)(1): a federal rent subsidy bars the grant only if
        # the $50 subsidy rule of 142G.31, subd. 6 applies to the family.
        subsidized = spm_unit("mn_mfip_has_rent_subsidy", year)
        exempt = spm_unit("mn_mfip_rent_subsidy_exempt", year)

        # The unit that the model pays can be larger than the lawful one. With the
        # grant on top, some families would get still more than the law gives. If
        # MFIP covers everybody but SNAP doesn't, such as a parent with temporary
        # protected status, the grant belongs to the family's MFIP cash. Without
        # cash the family has regular SNAP, and nobody gets both.
        everybody_in_unit = unit_is_everybody(spm_unit, period, parameters)
        has_cash = spm_unit("mn_mfip", period) > 0
        model_fits = ~has_member_outside_grant(spm_unit, period, parameters) | (
            everybody_in_unit & has_cash
        )
        return on_mfip & has_caregiver & model_fits & (~subsidized | exempt)
