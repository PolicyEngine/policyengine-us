from policyengine_us.model_api import *


class ms_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Mississippi TANF eligibility"
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.mdhs.ms.gov/wp-content/uploads/2018/02/MDHS_TANF-Eligibility-Flyer.pdf",
        "https://law.justia.com/codes/mississippi/title-43/chapter-17/section-43-17-1/",
        "https://www.law.cornell.edu/regulations/mississippi/Miss-Code-tit-18-pt-19",
        # PDF pages 194, 228-229, 239
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=194",
    )

    def formula(spm_unit, period, parameters):
        # The child or pregnant person, and a citizen or qualified noncitizen,
        # must be in the assistance unit. A roommate's child doesn't qualify it.
        person = spm_unit.members
        year = period.this_year
        in_unit = person("ms_tanf_is_assistance_unit_member", period)
        # Mississippi's age limit replaces the federal one, which also passes a
        # high school student of 18.
        federal_age_limit = parameters(
            period
        ).gov.hhs.tanf.cash.eligibility.age_limit.student
        child = person("ms_tanf_meets_child_age_limit", period)
        # Somebody whose income used to count can have left the case, such as a
        # relative on SSI or a grown child. Then a child qualifies only if deprived
        # of parental support, and a pregnant adult doesn't, because the manual has
        # no rule for her. The model doesn't test this for other families.
        somebody_left = person.spm_unit.any(
            person("is_related_to_head_or_spouse", year)
            & person("is_citizen_or_legal_immigrant", year)
            & ~in_unit
        )
        deprived = person("ms_tanf_is_deprived_of_parental_support", period)
        qualifies = where(
            person("age", year) < federal_age_limit,
            child | person("is_pregnant", year),
            person("is_person_demographic_tanf_eligible", period),
        )
        qualifies = where(somebody_left, child & deprived, qualifies)
        # A child on SSI is out of the unit but still qualifies its caretaker.
        ssi_child = (
            child
            & person("ms_tanf_is_family_member", period)
            & person("ms_tanf_receives_ssi", period)
            & (deprived | ~somebody_left)
        )
        demographic_eligible = spm_unit.any((in_unit & qualifies) | ssi_child)
        immigration_eligible = spm_unit.any(
            in_unit & person("is_citizen_or_legal_immigrant", year)
        )

        income_eligible = spm_unit("ms_tanf_income_eligible", period)
        resources_eligible = spm_unit("ms_tanf_resources_eligible", period)

        return (
            demographic_eligible
            & immigration_eligible
            & income_eligible
            & resources_eligible
        )
