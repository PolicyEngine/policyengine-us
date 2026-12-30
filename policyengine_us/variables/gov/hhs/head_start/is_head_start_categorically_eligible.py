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
    # Shared with head_start_qualifying_months. Enrollment can qualify a
    # family without cash. Abolition removes modeled eligibility only.
    # Reported receipt has its own timing rule. Only explicit enrollment
    # supplies an independent route, and CA and NH decide aid separately.
    eligible = False
    if has_input_for_period(person.simulation, "is_tanf_enrolled", month):
        state = person.household("state_code", month.this_year)
        eligible = person.spm_unit("is_tanf_enrolled", month) & (
            (state != StateCode.CA) & (state != StateCode.NH)
        )
    if parameters(month).gov.hhs.tanf.abolish_tanf:
        return eligible
    eligible = eligible | person.spm_unit("pa_tanf_eligible", month)
    # RSA 167:77-g. The modeled payment standard starts in July 2017.
    if month.start >= (2017, 7, 1):
        eligible = eligible | person.spm_unit("nh_fanf_eligible", month)
    return eligible


def head_start_foster_care_continues(person, period, parameters):
    # 45 CFR 1302.12(j)(1)-(3). Use calendar years for program years and
    # concurrent enrollment and placement as evidence of a determination.
    prior = period.last_year
    enrolled = person("is_enrolled_in_head_start", prior)
    if not enrolled.any():
        return enrolled
    # Reverification at the transition to preschool does not end the
    # succeeding-year protection in 42 USC 9840(a)(1)(B)(v).
    continuing = enrolled & any_month(person, prior, ["is_in_foster_care"])

    # Early Head Start continues throughout participation. A child under
    # three can have enrolled as an infant three calendar years earlier.
    age_limit = parameters(period).gov.hhs.head_start.early_head_start.age_limit
    early = (person("age", period) < age_limit) & ~person(
        "is_head_start_age_eligible", period
    )
    participating = early & enrolled & person("is_enrolled_in_head_start", period)
    for _ in range(int(age_limit) - 1):
        prior = prior.last_year
        participating = participating & person("is_enrolled_in_head_start", prior)
        continuing = continuing | (
            participating & any_month(person, prior, ["is_in_foster_care"])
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
        "https://uscode.house.gov/us/usc/119-124/t42/s9840a/#c",
        # HHS explains the statutory protection at 91 FR 81736-81737.
        "https://www.govinfo.gov/content/pkg/FR-2026-12-11/html/2026-25172.htm",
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
