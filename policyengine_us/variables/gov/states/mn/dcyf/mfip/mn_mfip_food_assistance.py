from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip._grant import (
    has_member_outside_grant,
    payable_grant,
)


class mn_mfip_food_assistance(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP food assistance"
    documentation = (
        "The food part of the MFIP grant. A family on MFIP gets it instead of "
        "SNAP, so the snap variable holds it. Income reduces the cash part of the "
        "grant first. The amount is 0 if cash and food together are less than $1, "
        "for a family that doesn't take up MFIP, and "
        "for one with a recipient of SSI or Minnesota Supplemental Aid, a foster "
        "child, a member who is neither a citizen nor a qualified noncitizen, or a "
        "second adult who may not be in the MFIP unit. MFIP leaves out the "
        "recipients, foster children, undocumented members and adults other than "
        "the parents and their spouses, and SNAP can cover some of them separately, "
        "which isn't modeled. By law, MFIP food also covers members with another "
        "lawful status, such as temporary protected status. The amount is also 0 "
        "where entries show that the adults are relatives, who can stay out of the "
        "grant, and where nothing shows whether a rent subsidy counts "
        "(mn_mfip_rent_subsidy_unclear)."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.26#stat.142G.26.3",
        "https://www.revisor.mn.gov/statutes/cite/142G.11#stat.142G.11.1",
        # State money pays the food portion of noncitizens SNAP doesn't cover.
        "https://www.revisor.mn.gov/statutes/cite/142G.11#stat.142G.11.2",
        "https://www.revisor.mn.gov/statutes/cite/142G.17#stat.142G.17.3",
        "https://www.revisor.mn.gov/statutes/cite/142G.19#stat.142G.19.2",
        # Families on MFIP get its food portion instead of a separate SNAP
        # benefit (footnote 26).
        "https://www.house.mn.gov/hrd/pubs/pap_mfip.pdf#page=16",
        # The cash portion falls first, so some families get food only (note 15).
        "https://www.lrl.mn.gov/docs/2026/other/261362.pdf#page=27",
    )
    defined_for = "mn_mfip_eligible"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        # The tanf amount follows this switch, a year at a time. A family whose
        # grant is food only has no tanf amount, so the switch is read here too.
        if parameters(year).gov.hhs.tanf.abolish_tanf:
            return 0
        food = min_(
            payable_grant(spm_unit, period, parameters),
            spm_unit("mn_mfip_food_portion", period),
        )
        on_mfip = spm_unit("tanf", year) > 0
        if not has_input_for_period(spm_unit.simulation, "tanf", year):
            # A family whose income leaves no cash in any month has no tanf. It
            # is still on MFIP for the food part if it takes up the program.
            food_only = spm_unit("mn_mfip", period) == 0
            takes_up = spm_unit("takes_up_tanf_if_eligible", year)
            on_mfip = on_mfip | (food_only & takes_up)
        outside_grant = has_member_outside_grant(spm_unit, period, parameters)
        unclear = spm_unit("mn_mfip_rent_subsidy_unclear", year)
        return where(on_mfip & ~outside_grant & ~unclear, food, 0)
