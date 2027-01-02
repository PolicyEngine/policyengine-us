from policyengine_us.model_api import *


class md_tca_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Maryland TCA assistance unit size"
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.06.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0300-Technical-Eligibility/0302%20Assistance%20Unit%20Composition%20rev%2011.22%20%281%29.doc",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("spm_unit_size", period.this_year)

    # Start with the November 2022 manual revision, like the earnings rules.
    def formula_2022_11(spm_unit, period, parameters):
        # An SSI recipient isn't in the unit (COMAR 07.03.03.06 C(12)). A
        # parent whose only child gets SSI is a unit of one (TCA Manual 302.2).
        on_ssi = spm_unit.members("ssi", period) > 0
        outside_unit = on_ssi | spm_unit.members("md_tca_excluded_adult_child", period)
        return spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(outside_unit)

    def formula_2022_12_01(spm_unit, period, parameters):
        # An undocumented immigrant can't be in the unit either (C(1)).
        person = spm_unit.members
        on_ssi = person("ssi", period) > 0
        immigration_status = person("immigration_status", period.this_year)
        undocumented = (
            immigration_status == immigration_status.possible_values.UNDOCUMENTED
        )
        outside_unit = (
            on_ssi | undocumented | person("md_tca_excluded_adult_child", period)
        )
        return spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(outside_unit)
