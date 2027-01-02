from policyengine_us.model_api import *


class nd_tanf_family_resources_ineligible(Variable):
    value_type = bool
    entity = Person
    label = "Member of a separately tested family excluded from North Dakota TANF"
    definition_period = MONTH
    defined_for = StateCode.ND
    # N.D.A.C. 75-02-01.2-01(10)(c), -22 and -63(6), PDF pages 4, 19, 42
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=19"

    def formula(person, period, parameters):
        spm = person.spm_unit
        head = person("nd_tanf_is_separate_family_head", period.this_year)
        split = spm.sum(head) > 1
        if not np.any(split):
            return split
        passes = person.tax_unit("nd_tanf_family_resources_eligible", period)
        # A different return cannot supply this family's eligible member
        # or dependent child.
        year = period.this_year
        tax = person.tax_unit
        excluded = (
            person("nd_tanf_receives_ssi", period)
            | person("nd_tanf_is_left_out_child", period)
            | person("nd_tanf_is_stepparent", period)
            | person("nd_tanf_is_outside_household", period)
        )
        status = person("is_citizen_or_legal_immigrant", year)
        child = person("is_person_demographic_tanf_eligible", period) & ~person(
            "nd_tanf_is_caretaker", period
        )
        deprived = person("nd_tanf_meets_deprivation_requirement", period)
        passes = passes & tax.any(status & ~excluded) & tax.any(child & deprived)
        return split & tax.any(head) & ~passes
