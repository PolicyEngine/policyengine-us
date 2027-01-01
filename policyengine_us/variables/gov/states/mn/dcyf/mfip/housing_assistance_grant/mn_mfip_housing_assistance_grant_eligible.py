from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip._grant import is_caregiver


class mn_mfip_housing_assistance_grant_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the Minnesota MFIP housing assistance grant"
    documentation = (
        "A family on MFIP gets the housing assistance grant unless only children "
        "are in the grant, or it has a federal rent subsidy without an exemption. "
        "The model pays it only to a family whose income leaves MFIP cash in every "
        "month of the year (mn_mfip_has_cash_all_year). By law, families with only "
        "the food part of MFIP get it too. The model sizes the MFIP grant by "
        "everybody in the household. So it gives no housing assistance grant to a "
        "family with a member whom MFIP leaves out, such as an SSI recipient or a "
        "foster child, with a second adult who may not be in the unit, or with "
        "adults whom entries show to be relatives, not parents. An entered tanf "
        "amount counts as holding the grant already, so nobody is eligible for more."
    )
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.32#stat.142G.32.1",
        "https://www.revisor.mn.gov/statutes/cite/142G.01#stat.142G.01.8",
        "https://www.revisor.mn.gov/statutes/cite/142G.17#stat.142G.17.3",
        "https://www.revisor.mn.gov/statutes/cite/142G.31#stat.142G.31.6",
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-072967.pdf#page=6",
    )
    defined_for = "mn_mfip_eligible"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        if has_input_for_period(spm_unit.simulation, "tanf", year):
            return False
        # The unit that the model pays can be larger than the lawful one. With the
        # grant on top, some families would get still more than the law gives. If
        # MFIP covers everybody but SNAP doesn't, such as a parent with temporary
        # protected status, the grant belongs to the family's MFIP cash.
        everybody_in_unit = spm_unit("mn_mfip_unit_is_everybody", period)

        # 142G.32, subd. 1(a)(2) and 142G.01, subd. 8: a unit without a caregiver
        # is a child-only case.
        has_caregiver = spm_unit.any(is_caregiver(spm_unit, year, parameters))

        # 142G.32, subd. 1(a)(1): a federal rent subsidy bars the grant only if
        # the $50 subsidy rule of 142G.31, subd. 6 applies to the family.
        subsidized = spm_unit("mn_mfip_has_rent_subsidy", year)
        exempt = spm_unit("mn_mfip_rent_subsidy_exempt", year)
        return (
            spm_unit("mn_mfip_has_cash_all_year", year)
            & everybody_in_unit
            & has_caregiver
            & (~subsidized | exempt)
        )
