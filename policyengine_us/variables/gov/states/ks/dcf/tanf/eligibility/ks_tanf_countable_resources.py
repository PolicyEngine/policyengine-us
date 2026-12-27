from policyengine_us.model_api import *


class ks_tanf_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kansas TANF countable resources"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    # K.A.R. 30-4-106(g)
    reference = "https://www.sos.ks.gov/publications/KAR/2022/2022_KAR_Volumes_Book_3.pdf#page=32"
    defined_for = StateCode.KS

    def formula(spm_unit, period, parameters):
        # K.A.R. 30-4-106(g) and KEESM 5200 exclude an SSI recipient's own
        # resources. Their share is subtracted from the unit aggregate, so
        # assets entered only as spm_unit_cash_assets, with no owner, still
        # count in full.
        total = spm_unit("spm_unit_cash_assets", period.this_year)
        person = spm_unit.members
        # Only SSI recipients are left out of the assistance unit.
        is_member = person("ks_tanf_is_assistance_unit_member", period.this_year)
        # Read the components from spm_unit_cash_assets.adds, so the
        # subtraction removes exactly the excluded members' share.
        components = spm_unit.simulation.tax_benefit_system.get_variable(
            "spm_unit_cash_assets"
        ).adds
        person_assets = add(person, period.this_year, components)
        excluded_assets = spm_unit.sum(person_assets * ~is_member)
        return max_(total - excluded_assets, 0)
