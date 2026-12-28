from policyengine_us.model_api import *


class snap_evenly_split_bill_share(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP share of a bill that counts if all members pay it evenly"
    documentation = (
        "The part of a housing or dependent care bill that counts if every member "
        "pays the same part of it. A member's part counts at the same share as that "
        "member's income. In a few states a noncitizen's part counts in full if the "
        "model calculates the unit's TANF, because the model counts that member in "
        "the TANF too."
    )
    unit = "/1"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(d)(1)",
        "https://uscode.house.gov/us/usc/t8/s1611/",
    )

    def formula(spm_unit, period, parameters):
        # Each member's per capita portion counts at that member's share:
        # ineligible students are nonhousehold members whose payments
        # are not the household's expense (273.11(d)(1));
        # the portion paid by prorated members is divided evenly among
        # household members with all but the ineligible members' shares
        # counted (273.11(c)(2)(iii)); and expenses of members sanctioned
        # under 273.11(c)(1) continue to count in their entirety.
        person = spm_unit.members
        share = person("snap_income_counted_share", period)
        p = parameters(period).gov.usda.snap.income.ineligible_members
        state = spm_unit.household("state_code_str", period)
        in_full = np.isin(state, p.calculated_tanf_full_bills_states) & spm_unit(
            "snap_unit_tanf_is_calculated", period
        )
        noncitizen = person("is_snap_state_discretion_ineligible_alien", period)
        share = where(spm_unit.project(in_full) & noncitizen, 1, share)
        size = spm_unit("spm_unit_size", period.this_year)
        # Subtract the uncounted portion of each member's per capita
        # payment rather than summing counted shares directly, so a
        # spm_unit_size exceeding the modeled member count leaves the
        # share at one.
        return max_(1 - spm_unit.sum(1 - share) / max_(size, 1), 0)
