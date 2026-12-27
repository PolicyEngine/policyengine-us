from policyengine_us.model_api import *


class md_tca_maximum_benefit(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland TCA maximum benefit"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.17.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.06.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0300-Technical-Eligibility/0302%20Assistance%20Unit%20Composition%20rev%2011.22%20(1).doc",
    )

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        p = parameters(period).gov.states.md.tca.maximum_benefit
        capped_size = min_(size, p.max_table_size)
        additional_size = size - capped_size
        base = p.main[capped_size]
        return base + p.additional * additional_size

    # Start with the November 2022 manual revision, like the earnings rules.
    def formula_2022_11(spm_unit, period, parameters):
        # An SSI recipient isn't in the assistance unit (COMAR 07.03.03.06
        # C(12)). A parent whose only child gets SSI is a unit of one (TCA
        # Manual 302.2).
        on_ssi = spm_unit.sum(spm_unit.members("ssi", period) > 0).astype(int)
        size = spm_unit("spm_unit_size", period.this_year) - on_ssi
        p = parameters(period).gov.states.md.tca.maximum_benefit
        capped_size = min_(max_(size, 1), p.max_table_size)
        additional_size = max_(size - capped_size, 0)
        standard = p.main[capped_size] + p.additional * additional_size
        # Nobody is left to pay when everyone gets SSI.
        return where(size > 0, standard, 0)
