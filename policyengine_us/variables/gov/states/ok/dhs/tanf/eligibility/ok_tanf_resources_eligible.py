from policyengine_us.model_api import *


class ok_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oklahoma TANF resources eligible"
    definition_period = MONTH
    reference = "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-10%20Circulation.pdf#page=18"
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.resources
        year = period.this_year
        resources = spm_unit("spm_unit_cash_assets", year)
        members = spm_unit.members
        cash_assets = (
            members("bank_account_assets", year)
            + members("stock_assets", year)
            + members("bond_assets", year)
        )
        receives_ssi = members("ok_tanf_receives_ssi", period)
        excluded_resources = spm_unit.sum(where(receives_ssi, cash_assets, 0))
        return resources - excluded_resources <= p.limit
