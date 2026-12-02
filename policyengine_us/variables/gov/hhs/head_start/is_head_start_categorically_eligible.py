from policyengine_us.model_api import *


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

        # An enrolled TANF family can qualify even when no payment is issued.
        tanf_enrolled = person.spm_unit("is_tanf_enrolled", period, options=[ADD]) > 0

        # Public assistance eligibility applies to the whole family.
        family_eligible = (
            add(person.spm_unit, period, ["tanf", "ssi", "snap"]) > 0
        ) | (
            add(
                person.spm_unit,
                period,
                ["receives_tanf", "receives_ssi", "receives_snap"],
            )
            > 0
        )

        pa_tanf_eligible = (
            person.spm_unit("pa_tanf_eligible", period, options=[ADD]) > 0
        ) & (not parameters(period).gov.hhs.tanf.abolish_tanf)
        return tanf_enrolled | pa_tanf_eligible | family_eligible | person_eligible
