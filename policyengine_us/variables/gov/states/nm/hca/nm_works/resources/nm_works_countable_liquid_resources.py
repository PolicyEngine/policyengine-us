from policyengine_us.model_api import *


class nm_works_countable_liquid_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Mexico Works countable liquid resources"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    reference = (
        "https://www.srca.nm.gov/parts/title08/08.102.0510.html",
        "https://www.hca.nm.gov/sites/default/files/wp/TANF-Final-State-Plan-2024-to-2026.pdf#page=20",
    )
    defined_for = StateCode.NM

    def formula(spm_unit, period, parameters):
        year = period.this_year
        cash = spm_unit("spm_unit_cash_assets", year)
        person = spm_unit.members
        member = person("nm_works_benefit_group_member", period)
        person_cash = add(
            person, year, ["bank_account_assets", "stock_assets", "bond_assets"]
        )
        member_cash = spm_unit.sum(where(member, person_cash, 0))
        return where(spm_unit.all(member), cash, member_cash)
