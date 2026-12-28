from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc.eligibility.non_financial.ma_eaedc_eligible_caretaker_family import (
    has_caretaker_family,
)
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc.eligibility.non_financial.ma_eaedc_eligible_disabled_dependent_present import (
    eligible_disabled_dependent,
)


class ma_eaedc_assistance_unit_member(Variable):
    value_type = bool
    default_value = True
    entity = Person
    label = "Member of the Massachusetts EAEDC assistance unit"
    definition_period = MONTH
    documentation = (
        "Before April 2025 the model counts the entire SPM unit. From April, "
        "ma_eaedc_reported_assistance_unit_membership overrides inference "
        "for each person with a report."
    )
    reference = (
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=53"
    )

    def formula_2025_04_01(person, period, parameters):
        spm_unit = person.spm_unit
        report = person("ma_eaedc_reported_assistance_unit_membership", period)
        candidate = report != report.possible_values.EXCLUDED
        arrangement = spm_unit("ma_eaedc_living_arrangement", period)
        types = arrangement.possible_values
        elderly_age = parameters(
            period
        ).gov.states.ma.dta.tcap.eaedc.age_threshold.elderly
        elderly = person("age_in_month", period) >= elderly_age
        disabled = person("is_disabled", period.this_year)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        ssi_eligible = person("is_ssi_eligible", period)
        individual_applicant = (
            candidate & (elderly | disabled) & head_or_spouse & ~ssi_eligible
        )

        # Infer membership from potential applicants before testing eligibility
        # on the resulting unit. Excluded people cannot establish a category.
        caretaker_family = has_caretaker_family(
            spm_unit, person, period, parameters, candidate
        )
        disability_caretaker = spm_unit.any(
            candidate & eligible_disabled_dependent(person, period, parameters)
        )
        individual_case = (
            ((arrangement == types.A) | (arrangement == types.D))
            & (spm_unit.sum(individual_applicant) == 1)
            & ~caretaker_family
            & ~disability_caretaker
        )
        inferred = individual_applicant | ~individual_case
        return where(
            report == report.possible_values.UNSPECIFIED,
            inferred,
            report == report.possible_values.INCLUDED,
        )
