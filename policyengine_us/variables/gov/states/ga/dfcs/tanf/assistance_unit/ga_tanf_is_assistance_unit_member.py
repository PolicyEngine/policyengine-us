from policyengine_us.model_api import *


class ga_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Georgia TANF assistance unit member"
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1205/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1305/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1630/",
        # Manual Transmittal 79 cover letter, PDF pages 1-2
        "https://pamms.dhs.ga.gov/dfcs/tanf/_attachments/cover-letter-mt-79.pdf#page=1",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.assistance_unit
        # Section 1205 keeps out of the unit anyone who receives SSI and
        # anyone who does not meet the citizenship requirement. Section 1305
        # keeps out a dependent child past the age limit.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        meets_citizenship = person("is_citizen_or_legal_immigrant", period.this_year)
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        meets_age = person("is_person_demographic_tanf_eligible", period)
        eligible = ~receives_ssi & meets_citizenship & ~(is_dependent & ~meets_age)
        if p.pregnant_woman_spouse_excluded:
            # Section 1205 keeps out the spouse of a pregnant woman when he
            # has no dependent children in the unit. Section 1630 budgets his
            # income. The spouse is the other person in a two-person marital
            # unit.
            is_pregnant = person("is_pregnant", period.this_year)
            marital_unit = person.marital_unit
            spouse_is_pregnant = (
                (marital_unit.nb_persons() == 2)
                & marital_unit.any(is_pregnant)
                & ~is_pregnant
            )
            has_dependent_child = person.spm_unit.any(eligible & is_dependent)
            return eligible & ~(spouse_is_pregnant & ~has_dependent_child)
        return eligible
