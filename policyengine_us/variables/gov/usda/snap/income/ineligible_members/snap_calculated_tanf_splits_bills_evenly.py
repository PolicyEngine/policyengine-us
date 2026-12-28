from policyengine_us.model_api import *


class snap_calculated_tanf_splits_bills_evenly(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP splits all of the unit's bills evenly beside calculated TANF"
    documentation = (
        "Whether every housing and dependent care bill is split evenly over the "
        "members, also if the payer is entered. SNAP counts all of the TANF that the "
        "model calculates. In most states the model counts a noncitizen there who "
        "can't get federal assistance, so that TANF is too large and SNAP too small. "
        "If this member pays a bill, an even split counts more of the bill than this "
        "member's own share and offsets a part of that. An entered tanf that differs "
        "from the amount that the model calculates changes nothing."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://uscode.house.gov/us/usc/t8/s1611/",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period).gov.usda.snap.income.ineligible_members
        state = person.household("state_code_str", period)
        # In these states the amount leaves such a member out or hardly depends on
        # one more member.
        by_payer = np.isin(state, p.calculated_tanf_bills_by_payer_states)
        # Refugees and other members with prorated income can get TANF.
        noncitizen = person("is_snap_state_discretion_ineligible_alien", period)
        prorated = person("is_snap_prorated_income_member", period)
        makes_tanf_too_large = prorated & noncitizen & ~by_payer
        rent_and_tax = add(person, period, ["rent", "real_estate_taxes"])
        shared_bills = person("share_of_spm_unit_bills_paid", period.this_year)
        pays = (rent_and_tax > 0) | (shared_bills > 0)
        return spm_unit("snap_unit_tanf_is_calculated", period) & spm_unit.any(
            makes_tanf_too_large & pays
        )
