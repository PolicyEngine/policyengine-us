from policyengine_us.model_api import *


class md_tca_maximum_benefit(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland TCA maximum benefit"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.06.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.17.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0300-Technical-Eligibility/0302%20Assistance%20Unit%20Composition%20rev%2011.22%20%281%29.doc",
    )

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        p = parameters(period).gov.states.md.tca.maximum_benefit
        return _grant_standard(size, p)

    def formula_2022_12_01(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        immigration_status = spm_unit.members("immigration_status", period.this_year)
        undocumented = (
            immigration_status == immigration_status.possible_values.UNDOCUMENTED
        )
        assistance_unit_size = size - spm_unit.sum(undocumented).astype(int)
        p = parameters(period).gov.states.md.tca.maximum_benefit
        # The payment schedule starts at one member.
        standard = _grant_standard(max_(assistance_unit_size, 1), p)
        return where(assistance_unit_size > 0, standard, 0)


def _grant_standard(size, p):
    capped_size = min_(size, p.max_table_size)
    additional_size = size - capped_size
    base = p.main[capped_size]
    return base + p.additional * additional_size
