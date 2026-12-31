from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dcf.tanf.ks_tanf_is_monthly_assistance_unit_member import (
    income_counts,
)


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
        # KEESM 5110 counts savings of a parent, spouse or child excluded
        # for immigration status. Leave out SSI recipients' savings by month.
        counted = income_counts(person, period)
        # Match the individually owned components of spm_unit_cash_assets.
        components = ["bank_account_assets", "stock_assets", "bond_assets"]
        person_assets = add(person, period.this_year, components)
        excluded_assets = spm_unit.sum(person_assets * ~counted)
        return max_(total - excluded_assets, 0)
