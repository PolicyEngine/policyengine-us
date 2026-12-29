from policyengine_us.model_api import *


class me_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Maine TANF"
    definition_period = MONTH
    reference = (
        "https://www.mainelegislature.org/legis/statutes/22/title22sec3762.html",
        "https://www.maine.gov/dhhs/ofi/programs-services/tanf",
        # 10-144 C.M.R. Ch. 331, Ch. II, Section A(2)
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=2",
    )
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        # Per 22 M.R.S. Section 3762 and 10-144 C.M.R. Chapter 331
        income_eligible = spm_unit("me_tanf_income_eligible", period)
        resources_eligible = spm_unit("me_tanf_resources_eligible", period)
        demographic_eligible = spm_unit("me_tanf_demographic_eligible", period)
        pregnancy_only = spm_unit("me_tanf_pregnancy_only", period)
        person = spm_unit.members
        legal_status = person("is_citizen_or_legal_immigrant", period.this_year)
        pregnancy = person("me_tanf_pregnancy_due_date_eligible", period)
        immigration_eligible = where(
            pregnancy_only,
            spm_unit.any(pregnancy & legal_status),
            spm_unit.any(legal_status),
        )
        # The federal age test counts anyone aged 18 in secondary school as a
        # child. Under 10-144 C.M.R. Ch. 331, Ch. II, Section A(2)(b), a
        # part-time student isn't one, so such a student can't qualify a unit
        # that has no Maine dependent child and nobody pregnant.
        person = spm_unit.members
        federal_child = person("is_person_demographic_tanf_eligible", period)
        maine_child = person("me_tanf_is_dependent_child", period) | person(
            "is_pregnant", period.this_year
        )
        only_part_time_students = spm_unit.any(federal_child) & ~spm_unit.any(
            maine_child
        )
        # When everyone receives SSI, nobody is left to assist.
        has_members = spm_unit("me_tanf_assistance_unit_size", period) > 0

        return (
            income_eligible
            & resources_eligible
            & demographic_eligible
            & ~only_part_time_students
            & immigration_eligible
            & has_members
        )
