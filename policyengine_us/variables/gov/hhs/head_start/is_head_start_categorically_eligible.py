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


def head_start_fanf_eligible(person, month, parameters):
    # RSA 167:77-g. The modeled payment standard starts in July 2017.
    # Abolition removes modeled TANF eligibility, not reported receipt.
    if month.start < (2017, 7, 1) or parameters(month).gov.hhs.tanf.abolish_tanf:
        return False
    return person.spm_unit("nh_fanf_eligible", month)


def head_start_foster_care_continues(person, period, parameters):
    # 45 CFR 1302.12(j)(1)-(3). Use calendar years for program years and
    # concurrent enrollment and placement as evidence of a determination.
    prior = period.last_year
    enrolled = person("is_enrolled_in_head_start", prior)
    if not enrolled.any():
        return enrolled
    p = parameters(period).gov.hhs.head_start
    age = person("age", period)
    preschool = person("is_head_start_age_eligible", period)
    # Moving from Early Head Start to preschool requires redetermination.
    prior_cutoff = person("head_start_age_at_public_school_cutoff", prior)
    already_preschool = max_(age - 1, prior_cutoff) >= p.minimum_preschool_age
    placed = any_month(person, prior, ["is_in_foster_care"])
    continuing = preschool & already_preschool & enrolled & placed

    # Early Head Start eligibility lasts throughout uninterrupted enrollment.
    early = ~preschool & (age < p.early_head_start.age_limit)
    participating = early & enrolled & person("is_enrolled_in_head_start", period)
    continuing = continuing | (participating & placed)
    for years_ago in range(2, int(p.early_head_start.age_limit)):
        prior = prior.last_year
        participating = participating & person("is_enrolled_in_head_start", prior)
        continuing = continuing | (
            participating
            & (age >= years_ago)
            & any_month(person, prior, ["is_in_foster_care"])
        )
    return continuing


class is_head_start_categorically_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Early Head Start or Head Start program eligible"
    definition_period = YEAR
    reference = (
        "https://headstart.gov/policy/45-cfr-chap-xiii/1302-12-determining-verifying-documenting-eligibility",
        "https://uscode.house.gov/us/usc/119-124/t42/s9840/#a-1-B-v",
        "https://www.hhs.gov/answers/programs-for-families-and-children/how-can-i-get-my-child-into-head-start/index.html",
        # ACF IM 22-03 interprets SNAP as qualifying public assistance
        # under 45 CFR 1302.12(c)(1)(ii).
        "https://www.headstart.gov/policy/im/acf-im-hs-22-03",
        "https://www.headstart.gov/ersea/article/snap-public-assistance-head-start-eligibility-faqs",
    )

    def formula(person, period, parameters):
        # We lack a determination date. Use the first month in care,
        # which can precede an application made after the placement ends.
        person_eligible = (
            person.household("is_homeless", period)
            | any_month(person, period, ["is_in_foster_care"])
            | head_start_foster_care_continues(person, period, parameters)
        )

        # A family can be eligible for New Hampshire FANF with a zero cash grant.
        family_eligible = (
            (add(person.spm_unit, period, list(HEAD_START_ASSISTANCE_AMOUNTS)) > 0)
            | family_receives_tanf(person.spm_unit, period)
            # Another family's entry of that status stores false for this one.
            | person.spm_unit("az_tanf_withheld_aid", period)
            | (add(person.spm_unit, period, list(HEAD_START_REPORTED_ASSISTANCE)) > 0)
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
