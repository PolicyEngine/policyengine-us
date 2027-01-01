from policyengine_us.model_api import *
from policyengine_us.tools.cash_assets import cash_assets_without
from policyengine_us.tools.shared_household_amounts import (
    share_positive_household_amount,
)
from policyengine_us.variables.gov.states.sd.dss.tanf.eligibility.sd_tanf_reported_real_estate_equity import (
    latest_reported_real_estate_equity,
)
from policyengine_us.variables.gov.states.sd.dss.tanf.sd_tanf_parent_of_dependent_child import (
    grandparent_may_be_parent,
)


class sd_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "South Dakota TANF resources eligible"
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A04%3A01.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A04%3A02.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A04%3A03.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A04%3A04.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A05.html",
    )
    defined_for = StateCode.SD

    def formula_1997_09_01(spm_unit, period, parameters):
        limit = parameters(period).gov.states.sd.dss.tanf.resources.limit
        year = period.this_year
        cash_assets = spm_unit("spm_unit_cash_assets", year)
        # Exclude the home and omit land held in trust by the U.S. government
        # for a unit member from the equity input (ARSD 67:10:04:04(9)).
        household_equity = spm_unit.household(
            "household_other_real_estate_equity", year
        )
        share = share_positive_household_amount(spm_unit, household_equity)
        # Property counts if it is available to a member (67:10:04:02), and a
        # caretaker relative other than the parent isn't one (67:10:01:05(5)).
        no_parent = spm_unit("sd_tanf_no_parent_in_unit", year)
        # The unit's own entry goes before both.
        reported = latest_reported_real_estate_equity(spm_unit, period)
        equity = where(reported >= 0, reported, where(no_parent, 0, share))
        # A unit total counts in full less any accounts attributed to
        # nonmembers. Without ownership details there is nothing to deduct.
        member = spm_unit.members("sd_tanf_is_assistance_unit_member", period)
        member_cash = cash_assets_without(
            spm_unit,
            year,
            ~member,
            ["bank_account_assets", "stock_assets", "bond_assets"],
        )
        # A parent's savings count, and a grandparent may be one too.
        members_only = no_parent & ~grandparent_may_be_parent(spm_unit, period)
        resources = where(members_only, member_cash + equity, cash_assets + equity)
        # Compare the combined amount to the limit in whole cents.
        return np.round(resources, 2) <= limit
