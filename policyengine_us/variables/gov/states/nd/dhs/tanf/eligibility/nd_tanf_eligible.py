from policyengine_us.model_api import *


class nd_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for North Dakota TANF"
    definition_period = MONTH
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_110_15.htm",
        # N.D.A.C. 75-02-01.2-37, PDF pages 29-30
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=29",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_110_10.htm",
    )
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        # SSI recipients may not be included, so somebody else must qualify.
        # A caretaker still can when the only child, under 18, receives SSI.
        person = spm_unit.members
        ssi = person("nd_tanf_receives_ssi", period)
        failed = person("nd_tanf_family_resources_ineligible", period)
        is_caretaker = person("nd_tanf_is_caretaker", period) & ~failed
        immigration_status = person("is_citizen_or_legal_immigrant", period.this_year)
        qualifies = person("is_person_demographic_tanf_eligible", period) & ~failed
        is_child = qualifies & ~is_caretaker
        is_minor = person("age_in_month", period) < 18
        # A child with two able parents at home isn't a dependent child. Such a child
        # counts only where somebody else meets the requirement and nobody is left out
        # (nd_tanf_budgets_stepfamily).
        meets_deprivation = person("nd_tanf_meets_deprivation_requirement", period)
        left_out_child = person("nd_tanf_is_left_out_child", period)
        counts = meets_deprivation | (
            is_child
            & ~left_out_child
            & person.spm_unit.any(qualifies & meets_deprivation)
        )
        dependent_child = is_child & counts
        sole_child_on_ssi = (spm_unit.sum(dependent_child) == 1) & spm_unit.any(
            dependent_child & ssi & is_minor
        )
        other_adult = person("nd_tanf_is_stepparent", period) | person(
            "nd_tanf_is_outside_household", period
        )
        caretaker = spm_unit.any(
            is_caretaker & ~ssi & ~other_adult & immigration_status
        )
        # A young caretaker of children isn't the household's child.
        young_caretaker = (
            is_caretaker
            & ~person("is_pregnant", period)
            & person.spm_unit.any(is_child)
        )
        demographic_eligible = demographic_eligible & (
            spm_unit.any(qualifies & ~ssi & ~young_caretaker & counts)
            | (sole_child_on_ssi & caretaker)
        )
        left_out = failed | ssi | other_adult | left_out_child
        immigration_eligible = spm_unit.any(immigration_status & ~left_out)
        income_eligible = spm_unit("nd_tanf_income_eligible", period)
        resources_eligible = spm_unit("nd_tanf_resources_eligible", period)
        denied = (
            is_caretaker
            & is_minor
            & person("nd_tanf_minor_caretaker_denied_living_apart", period)
        )
        living_arrangement_denied = spm_unit.any(denied) & ~spm_unit.any(~is_minor)
        return (
            demographic_eligible
            & ~living_arrangement_denied
            & immigration_eligible
            & income_eligible
            & resources_eligible
        )
