from policyengine_us.model_api import *


class mi_ccap_child_income_waived(Variable):
    value_type = bool
    entity = Person
    label = "Child qualifies for a Michigan CDC income waiver"
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        # PDF pages 15-17
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/703.pdf#page=15",
    )

    def formula(person, period, parameters):
        spm_unit = person.spm_unit
        year = period.this_year
        # The foster care category follows the child with the active case.
        foster_care = person("is_in_foster_care", period)
        # The model represents open protective services cases and FIP or SSI
        # receipt at the unit level, and homelessness at the household level.
        protective_services = spm_unit.any(
            person("receives_or_needs_protective_services", year)
        )
        receives_ssi = spm_unit.any(
            (person("ssi", period) > 0) | person("receives_ssi", period)
        )
        fip_related = spm_unit("is_tanf_enrolled", period) | receives_ssi
        homeless = person.household("is_homeless", year)
        return foster_care | protective_services | fip_related | homeless
