from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip._grant import (
    has_member_outside_grant,
)


class mn_mfip_food_assistance(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP food assistance"
    documentation = (
        "The food part of the MFIP grant. A family on MFIP gets it instead of "
        "SNAP, so the snap variable holds it. Income reduces the cash part of the "
        "grant first, so a family with cash gets the whole food portion. The amount "
        "is 0, and the family keeps the regular SNAP calculation, if its income "
        "leaves no cash in some month of the year (mn_mfip_has_cash_all_year), if "
        "it doesn't take up MFIP, or if nothing shows whether a rent subsidy counts "
        "(mn_mfip_rent_subsidy_unclear). The same holds for a family with a member "
        "whom MFIP leaves out or who may not be in the MFIP unit "
        "(mn_mfip_unit_is_everybody), because SNAP can cover some of them "
        "separately, which isn't modeled, and for one with a member who is neither "
        "a citizen nor a qualified noncitizen. By law, MFIP food also covers "
        "members with another lawful status, such as temporary protected status."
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
        # The cash portion falls first (note 15).
        "https://www.lrl.mn.gov/docs/2026/other/261362.pdf#page=27",
    )
    defined_for = "mn_mfip_eligible"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        # The tanf amount follows this switch, a year at a time.
        if parameters(year).gov.hhs.tanf.abolish_tanf:
            return 0
        on_mfip = spm_unit("tanf", year) > 0
        if not has_input_for_period(spm_unit.simulation, "tanf", year):
            # A rent subsidy can use up the cash. Such a family has no tanf amount,
            # but it is still on MFIP for the food part if it takes up the program.
            cash_is_used_up = spm_unit("mn_mfip", period) == 0
            takes_up = spm_unit("takes_up_tanf_if_eligible", year)
            on_mfip = on_mfip | (cash_is_used_up & takes_up)
        gets_food = (
            on_mfip
            & spm_unit("mn_mfip_has_cash_all_year", year)
            & ~has_member_outside_grant(spm_unit, period)
            & ~spm_unit("mn_mfip_rent_subsidy_unclear", year)
        )
        return gets_food * spm_unit("mn_mfip_food_portion", period)
