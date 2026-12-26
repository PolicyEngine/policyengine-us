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
        related = person("is_related_to_head_or_spouse", year)
        family_member = person("ms_tanf_is_family_member", period)
        # The child's ids can bring in a parent who is marked as not related. Then
        # two parents who can both work have to pass the test of their hours. The
        # model doesn't test the hours of parents who count without the ids.
        parent_joined = person.spm_unit.any(family_member & ~related)
        under_18 = person("ms_tanf_meets_child_age_limit", period)
        claim_ended = (
            under_18
            & parent_joined
            & ~person("ms_tanf_is_deprived_of_parental_support", period)
        )
        child = under_18 & ~claim_ended
        federal_test = person("is_person_demographic_tanf_eligible", period)
        # A child with a birthday in January can be 18 from the first of the year.
        # This formula knows only the birth month. It doesn't read the exact date in
        # ss_calculator_birth_date. So in January the federal test decides, too.
        born_in_january = person("social_security_birth_month", year) == 1
        child &= federal_test | ~(born_in_january & (period.start.month == 1))
        qualifies = where(
            person("age", year) < federal_age_limit,
            child | person("is_pregnant", year),
            federal_test,
        )
        # Somebody whose income used to count can have left the case, such as a
        # relative on SSI or a grown child. Then a pregnant adult doesn't qualify
        # it, because the manual has no rule for her.
        somebody_left = person.spm_unit.any(
            related & person("is_citizen_or_legal_immigrant", year) & ~in_unit
        )
        # The same holds when the hours of two parents end the claim of their
        # children. If another child still qualified, those children aren't members.
        parents_work = person.spm_unit.any(family_member & claim_ended)
        qualifies = where(somebody_left | parents_work, child, qualifies)
        # A child on SSI is out of the unit but still qualifies its caretaker.
        ssi_child = child & family_member & person("ms_tanf_receives_ssi", period)
        # In a case that the entries leave open, the federal test decides.
        demographic_eligible = where(
            spm_unit("ms_tanf_case_is_unsettled", period),
            spm_unit.any(in_unit & federal_test),
            spm_unit.any((in_unit & qualifies) | ssi_child),
        )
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
