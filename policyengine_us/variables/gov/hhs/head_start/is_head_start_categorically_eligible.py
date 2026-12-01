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

        spm_unit = person.spm_unit
        # Family-level eligibility includes documented TANF in any month.
        certified_tanf = (
            spm_unit("nd_tanf_certified_eligible", period, options=[ADD]) > 0
        )
        family_eligible = (
            (add(spm_unit, period, ["tanf", "ssi", "snap"]) > 0)
            | (
                add(
                    spm_unit, period, ["receives_tanf", "receives_ssi", "receives_snap"]
                )
                > 0
            )
            | certified_tanf
        )

        return family_eligible | person_eligible
