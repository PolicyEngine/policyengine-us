from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dcf.tanf.ks_tanf_payment_withheld import (
    family_receives_tanf,
)
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_unit_is_unsettled import (
    is_unsettled,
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


def head_start_de_tanf_recipient(person, month, parameters):
    # DSSM 2006: a recipient entitled to less than $10 gets no check, "but is
    # considered a recipient for other purposes." The model's parameters go
    # back to 2015. Before that, it can't work out this grant for every family.
    if month.start < (2015, 1, 1) or parameters(month).gov.hhs.tanf.abolish_tanf:
        return False
    spm_unit = person.spm_unit
    # While somebody's place in the unit is open and everybody counts, the right
    # unit can be smaller and over its limit. So this grant shows nothing.
    everybody_counts = spm_unit("de_tanf_assistance_unit_size", month) == spm_unit(
        "spm_unit_size", month.this_year
    )
    return (
        spm_unit("takes_up_tanf_if_eligible", month.this_year)
        & spm_unit("de_tanf_eligible", month)
        & (spm_unit("de_tanf", month) == 0)
        & ~(everybody_counts & is_unsettled(person, month, parameters))
    )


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
        # DSSM 2006
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/2000.pdf#page=7",
    )

    def formula(person, period, parameters):
        # Person-level: child's own status (not aggregated across family)
        person_eligible = person.household("is_homeless", period) | person(
            "was_in_foster_care", period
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
            family_eligible = (
                family_eligible
                | person.spm_unit("tanf_grant_withheld", month)
                | head_start_fanf_eligible(person, month, parameters)
                | head_start_de_tanf_recipient(person, month, parameters)
            )

        return family_eligible | person_eligible
