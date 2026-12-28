from policyengine_us.model_api import *


class md_tca_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland TCA countable unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.13.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0907%20Income%20Calculation%20of%20Ineligible%20Member%20rev%2011.22.doc",
    )

    def formula(spm_unit, period, parameters):
        return add(spm_unit, period, ["tanf_gross_unearned_income"])

    def formula_2022_11(spm_unit, period, parameters):
        # An SSI recipient is outside the assistance unit, and none of that
        # person's income counts (TCA Manual 907.2 B).
        person = spm_unit.members
        on_ssi = person("ssi", period) > 0
        unearned = person("tanf_gross_unearned_income", period)
        return spm_unit.sum(where(on_ssi, 0, unearned))
