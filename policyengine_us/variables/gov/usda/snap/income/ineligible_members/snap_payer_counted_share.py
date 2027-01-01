from policyengine_us.model_api import *


class snap_payer_counted_share(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP share of a housing or dependent care bill that counts if this person pays it"
    documentation = (
        "A bill counts at the same share as the income of the member who pays "
        "it: in full for most members, all but the ineligible members' shares "
        "for a prorated member and zero for a nonhousehold member whose "
        "income is excluded. In "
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
        prorated_pay_all = person.spm_unit(
            "snap_prorated_members_pay_all_bills", period
        )
        # A nonhousehold member with income can pay a separate bill.
        nonmember = person("is_snap_nonhousehold_member", period)
        has_income = person("snap_own_income_person", period) > 0
        fraction = person.spm_unit("snap_prorated_income_fraction", period)
        return where(prorated_pay_all & ~(nonmember & has_income), fraction, share)
