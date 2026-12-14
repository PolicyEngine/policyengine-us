from policyengine_us.model_api import *


class ma_eaedc_assistance_unit_member(Variable):
    value_type = bool
    default_value = True
    entity = Person
    label = "Member of the Massachusetts EAEDC assistance unit"
    definition_period = MONTH
    documentation = (
        "Report who applies for or receives EAEDC when household characteristics "
        "alone cannot identify the applicants. A reported size sets the standard "
        "but does not identify whose income counts."
    )
    reference = (
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=53"
    )

    def formula_2025_04_01(person, period, parameters):
        spm_unit = person.spm_unit
        arrangement = spm_unit("ma_eaedc_living_arrangement", period)
        types = arrangement.possible_values
        elderly_age = parameters(
            period
        ).gov.states.ma.dta.tcap.eaedc.age_threshold.elderly
        elderly = person("monthly_age", period) >= elderly_age
        disabled = person("is_disabled", period.this_year)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        ssi_eligible = person("is_ssi_eligible", period)
        individual_applicant = (elderly | disabled) & head_or_spouse & ~ssi_eligible

        # Infer one applicant in A and D when the demographics identify a
        # single elderly or disabled applicant and no caretaker category.
        caretaker_family = spm_unit("ma_eaedc_eligible_caretaker_family", period)
        disability_caretaker = spm_unit(
            "ma_eaedc_eligible_disabled_dependent_present", period
        )
        individual_case = (
            ((arrangement == types.A) | (arrangement == types.D))
            & (spm_unit.sum(individual_applicant) == 1)
            & ~caretaker_family
            & ~disability_caretaker
        )
        return individual_applicant | ~individual_case
