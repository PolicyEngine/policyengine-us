from policyengine_us.model_api import *


class is_snap_resource_excluded_person(Variable):
    value_type = bool
    entity = Person
    label = "SNAP excludes this person's resources"
    documentation = (
        "Whether the person receives SSI or public assistance (TANF cash), "
        "so 7 CFR 273.8(e)(17) excludes their resources."
    )
    definition_period = MONTH
    reference = "https://www.ecfr.gov/current/title-7/subtitle-B/chapter-II/subchapter-C/part-273/subpart-D/section-273.8#p-273.8(e)(17)"

    def formula(person, period, parameters):
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # TANF cash is modeled at the SPM-unit level (annual aid status or monthly
        # `receives_tanf`), so every member of a unit receiving TANF is treated
        # as a PA recipient (known unit-level TANF modeling limitation). Arkansas
        # is the exception: somebody outside the TEA unit receives nothing. If the
        # model finds no qualifying child, the TANF was entered, and nothing shows
        # whom it covers.
        spm_unit = person.spm_unit
        unit_receives_tanf = spm_unit(
            "is_tanf_recipient_paid_or_withheld", period.this_year
        ) | spm_unit("receives_tanf", period)
        unit_is_known = (
            spm_unit.household("state_code_str", period) == "AR"
        ) & spm_unit.any(person("ar_tea_qualifying_child", period))
        in_tanf_unit = ~unit_is_known | person("ar_tea_unit_member", period)
        return receives_ssi | (unit_receives_tanf & in_tanf_unit)
