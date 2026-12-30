from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility._pregnancy import (
    dependent_child,
    qualifying_pregnancy,
)
from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility.ne_adc_unit_member import (
    monthly_qualification,
)


class ne_adc_grant_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Number of people in the Nebraska ADC grant unit"
    definition_period = MONTH
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/468%20NAC%202%20%2808-29-2022%29.pdf#page=4"
    defined_for = StateCode.NE

    def formula(spm_unit, period, parameters):
        return spm_unit("ne_adc_unit_size", period)

    def formula_2015_07_01(spm_unit, period, parameters):
        immigration_eligible = monthly_qualification(
            spm_unit.members, period, parameters, grant=True
        )
        # Only subtract people still included in the assistance unit.
        members = spm_unit.members("ne_adc_unit_member", period)
        excluded_members = spm_unit.sum(members & ~immigration_eligible)
        size = max_(spm_unit("ne_adc_unit_size", period) - excluded_members, 0)
        person = spm_unit.members
        included = members & immigration_eligible
        pregnant = included & qualifying_pregnancy(person, period, parameters)
        unborn = spm_unit.sum(pregnant)
        # 468 NAC 2-007.01. Without another dependent child, include
        # only the pregnant members and their spouses with the unborn.
        has_child = spm_unit.any(members & dependent_child(person, period, parameters))
        head = person("is_tax_unit_head", period.this_year)
        spouse = person("is_tax_unit_spouse", period.this_year)
        couple = (
            person.marital_unit.any(pregnant)
            | (head & person.tax_unit.any(spouse & pregnant))
            | (spouse & person.tax_unit.any(head & pregnant))
        )
        adults = spm_unit.sum(included & couple)
        return where((unborn > 0) & ~has_child, adults, size) + unborn
