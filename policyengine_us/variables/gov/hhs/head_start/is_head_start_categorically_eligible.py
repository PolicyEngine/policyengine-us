from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dcf.tanf.ks_tanf_payment_withheld import (
    family_receives_tanf,
)

# Public assistance that makes a family categorically eligible for Head
# Start: benefit amounts, and reported receipt for families the model gives
# no benefit. head_start_qualifying_months reads the same lists.
HEAD_START_ASSISTANCE_AMOUNTS = ("tanf", "ssi", "snap", "ne_adc_has_unissued_grant")
HEAD_START_REPORTED_ASSISTANCE = (
    "receives_tanf",
    "receives_ssi",
    "receives_snap",
    "nd_tanf_certified_eligible",
)


def head_start_assistance(person, period, programs):
    # Supplied values bypass the state restriction on calculated benefits.
    total = 0
    for program in programs:
        amount = add(person.spm_unit, period, [program])
        if program == "nd_tanf_certified_eligible":
            amount = where(
                person.household("state_code", period.this_year) == StateCode.ND,
                amount,
                0,
            )
        elif program == "ne_adc_has_unissued_grant":
            amount = where(
                person.household("state_code", period.this_year) == StateCode.NE,
                amount,
                0,
            )
        total = total + amount
    return total > 0


def head_start_fanf_eligible(person, month, parameters):
    # RSA 167:77-g. The modeled payment standard starts in July 2017.
    # Abolition removes modeled TANF eligibility, not reported receipt.
    if month.start < (2017, 7, 1) or parameters(month).gov.hhs.tanf.abolish_tanf:
        return False
    return person.spm_unit("nh_fanf_eligible", month)


class is_head_start_categorically_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Early Head Start or Head Start program eligible"
    definition_period = YEAR
    reference = (
        "https://headstart.gov/policy/45-cfr-chap-xiii/1302-12-determining-verifying-documenting-eligibility",
        "https://www.hhs.gov/answers/programs-for-families-and-children/how-can-i-get-my-child-into-head-start/index.html",
        # ACF IM 22-03 interprets SNAP as qualifying public assistance
        # under 45 CFR 1302.12(c)(1)(ii).
        "https://www.headstart.gov/policy/im/acf-im-hs-22-03",
        "https://www.headstart.gov/ersea/article/snap-public-assistance-head-start-eligibility-faqs",
    )

    def formula(person, period, parameters):
        # Person-level: child's own status (not aggregated across family)
        person_eligible = person.household("is_homeless", period) | person(
            "was_in_foster_care", period
        )

        # A family can be eligible for New Hampshire FANF with a zero cash grant.
        family_eligible = (
            head_start_assistance(person, period, HEAD_START_ASSISTANCE_AMOUNTS)
            | family_receives_tanf(person.spm_unit, period)
            # Another family's entry of that status stores false for this one.
            | person.spm_unit("az_tanf_withheld_aid", period)
            | head_start_assistance(person, period, HEAD_START_REPORTED_ASSISTANCE)
        )
        # A yearly read of a monthly flag would only check December.
        for month in period.get_subperiods(MONTH):
            family_eligible = family_eligible | person.spm_unit(
                "tanf_grant_withheld", month
            )
            family_eligible = family_eligible | head_start_fanf_eligible(
                person, month, parameters
            )

        return family_eligible | person_eligible
