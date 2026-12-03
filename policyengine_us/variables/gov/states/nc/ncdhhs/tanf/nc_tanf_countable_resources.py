from policyengine_us.model_api import *


class nc_tanf_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Carolina TANF countable resources"
    unit = USD
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    quantity_type = STOCK
    reference = (
        # PDF pages 6-7
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2071%20-%20adult%20and%20family%20support/subchapter%20w/subchapter%20w%20rules.pdf#page=6",
        # PDF pages 1-4
        "https://policies.ncdhhs.gov/wp-content/uploads/wf115.pdf#page=1",
    )
    defined_for = StateCode.NC

    def formula(spm_unit, period, parameters):
        # 10A NCAC 71W .0407(d)-(e) and Work First Manual section 115, II:
        # cash, checking and savings accounts, stocks, bonds and mutual fund
        # shares count; motor vehicles, real property and retirement funds do
        # not. Simplification: .0407(d)(3) and (e)(5) exclude the part of a
        # checking account that is the month's income deposited for the
        # family's needs, but bank_account_assets has no such split, so the
        # full balance counts.
        total = spm_unit("spm_unit_cash_assets", period.this_year)
        # A parent's resources count unless they receive SSI. A child's
        # individually owned resources count only if included in the payment.
        person = spm_unit.members
        child = person("nc_tanf_is_dependent_child", period)
        immigrant = person("nc_tanf_immigration_eligible", period.this_year)
        excluded = person("nc_tanf_receives_ssi", period) | (child & ~immigrant)
        # Subtract the excluded members' share from the aggregate, so inputs
        # that supply only spm_unit_cash_assets keep their aggregate value.
        components = spm_unit.simulation.tax_benefit_system.get_variable(
            "spm_unit_cash_assets"
        ).adds
        person_assets = add(person, period.this_year, components)
        excluded_assets = spm_unit.sum(person_assets * excluded)
        return max_(total - excluded_assets, 0)
