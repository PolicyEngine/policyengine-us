from policyengine_us.model_api import *


# Implicit SSI living-arrangement invariant: an OSS-eligible person is
# always OWN_HOUSEHOLD in ssi_federal_living_arrangement. None of the
# three reduction triggers fires for a legitimate ALF/AFCH/MHRTF
# resident: MEDICAL_TREATMENT_FACILITY requires Medicaid paying >50%
# (OSS exists because it is not); CHILD_IN_PARENTAL_HOUSEHOLD requires
# under-18 (OSS requires aged/blind/disabled); ANOTHER_PERSONS_HOUSEHOLD
# requires free shelter and meals from a private household (OSS
# residents pay the provider). FAC 65A-2 gates eligibility on facility
# type, not on SSI code, so this formula does not cross-check against
# ssi_federal_living_arrangement; inconsistent inputs (e.g. setting
# both fl_oss_community_care_type = ALF and
# ssi_lives_in_medical_treatment_facility = True) will produce
# nonsensical results.
class fl_oss_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Florida OSS eligible"
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://www.flrules.org/gateway/RuleNo.asp?title=PUBLIC%20ASSISTANCE&ID=65A-2.032",
        "https://www.flrules.org/gateway/RuleNo.asp?title=PUBLIC%20ASSISTANCE&ID=65A-2.033",
        "https://ffic.myflfamilies.com/manual/200.pdf",
        "https://secure.ssa.gov/poms.nsf/lnx/0502302010#b",
    )
    documentation = """
    Maps the DCF ESS Program Policy Manual 0240.0118 OSS eligibility criteria
    to the inputs the model can represent:

      1. Age 65+ or 18+ blind/disabled (Title XVI)  -> is_ssi_eligible, less
                                                        people disabled only
                                                        under section 1619(a)
      2. Living in Florida with intent to remain     -> defined_for StateCode.FL
                                                        (state modeled; "intent
                                                        to remain" not an input)
      3. US citizen or qualified noncitizen          -> is_ssi_eligible
                                                        (SSI immigration test)
      4. Income within Department standards          -> income_within_standard
      5. Assets within SSI standards                 -> is_ssi_eligible
                                                        (SSI resource test)
      6. Applies/pursues all other benefits          -> not modeled (behavioral;
                                                        no input)
      7. Lives in a licensed ALF/AFCH/MHRTF meeting  -> in_facility (facility
         the individual's needs                         type; licensure and
                                                        needs-match not modeled)
      8. Certified by a counselor as in need         -> not modeled
                                                        (administrative; no input)

    Criteria 2, 6, and 8 are administrative or behavioral gates with no
    representation in a static household snapshot; they are treated as met.
    This over-includes only households that satisfy the financial, categorical,
    and facility conditions but would fail an administrative gate.
    """

    def formula(person, period, parameters):
        p = parameters(period).gov.states.fl.dcf.oss
        # POMS SI 02302.010 B.2 lets States that pay a supplement, under
        # Federal or State administration, choose whether to supplement
        # section 1619(a) payments, and B.2.b lists Florida among the States
        # that do not. The ESS Program Policy Manual's OSS chapters (0200 and
        # 2600) do not mention section 1619, so a person who is SSI disabled
        # only through section 1619(a) is not categorically eligible.
        section_1619a_only = person(
            "is_ssi_disabled_only_under_section_1619a", period.this_year
        )
        categorically_eligible = person("is_ssi_eligible", period) & ~section_1619a_only
        living_arrangement = person("fl_oss_living_arrangement", period)
        LA = living_arrangement.possible_values
        in_facility = living_arrangement != LA.NONE
        program_track = person("fl_oss_program_track", period)
        has_track = program_track != program_track.possible_values.NONE
        is_protected = program_track == program_track.possible_values.PROTECTED
        track_valid = where(is_protected, p.protected.in_effect, has_track)
        # FAC 65A-2.033(1): "receiving SSI checks" (Group 1).
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # FAC 65A-2.033(2): income within OSS income standard (Group 2).
        income_standard = person("fl_oss_income_standard", period)
        countable_income = person("ssi_countable_income_monthly", period)
        income_within_standard = countable_income <= income_standard
        return (
            categorically_eligible
            & in_facility
            & track_valid
            & (receives_ssi | income_within_standard)
        )
