from policyengine_us.model_api import *


class snap_payer_counted_share(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP share of a housing or dependent care bill that counts if this person pays it"
    documentation = (
        "A bill counts at the same share as the income of the member who pays "
        "it: in full for most members, all but the ineligible members' shares "
        "for a prorated member and not at all for an ineligible student. In "
        "Texas a prorated member pays every bill if no other household member "
        "has income."
    )
    unit = "/1"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(d)(1)",
        # Texas, A-1362.3
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1360-determining-countable-income-special-household-situations",
    )

    def formula(person, period, parameters):
        share = person("snap_income_counted_share", period)
        p = parameters(period).gov.usda.snap.income
        state = person.household("state_code_str", period)
        listed = np.isin(state, p.ineligible_members.sole_income_member_pays_states)
        has_income = person("snap_own_income_person", period) > 0
        prorated = person("is_snap_prorated_income_member", period)
        # An ineligible student is not a household member. A student with
        # income can pay a bill that isn't the household's.
        student = person("is_snap_ineligible_student", period)
        others = ~prorated & ~student
        # Cash assistance for the unit is income that other members share.
        unit_aid = add(person.spm_unit, period, p.sources.unearned_spm_unit) > 0
        only_prorated_have_income = (
            person.spm_unit.any(prorated & has_income)
            & ~person.spm_unit.any(others & has_income)
            & ~unit_aid
        )
        paid_by_prorated = listed & only_prorated_have_income & ~(student & has_income)
        fraction = person.spm_unit("snap_prorated_income_fraction", period)
        return where(paid_by_prorated, fraction, share)
