from importlib import import_module

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)

in_msp_spouse = import_module(
    "policyengine_us.variables.gov.states.in.fssa.msp._in_msp_spouse"
).in_msp_spouse


class msp_asset_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Medicare Savings Program asset eligible"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396d#p",
        "https://www.law.cornell.edu/uscode/text/42/1382b",
        "https://www.medicare.gov/basics/costs/help/medicare-savings-programs",
        "https://www.medicareinteractive.org/understanding-medicare/"
        "cost-saving-programs/medicare-savings-programs-qmb-slmb-qi/"
        "medicare-savings-program-income-and-asset-limits",
        "https://www.law.cornell.edu/uscode/text/42/1396a#r_2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicare.savings_programs.eligibility
        state_code = person.household("state_code_str", period)
        # Check if asset test applies (some states have eliminated it)
        asset_test_applies = p.asset.applies[state_code]
        # If asset test doesn't apply, everyone is asset-eligible
        personal_resources = person("ssi_countable_resources", period.this_year)
        married = person.spm_unit("spm_unit_is_married", period.this_year)
        countable_resources = where(
            married,
            person.marital_unit.sum(personal_resources),
            personal_resources,
        )
        if (
            np.any(state_code == "IN")
            and parameters(period).gov.states["in"].fssa.msp.community_resource_budget
        ):
            spouse = in_msp_spouse(person, period)
            married = where(state_code == "IN", spouse >= 0, married)
            countable_resources = where(
                state_code == "IN",
                personal_resources + msp_spouse_value(personal_resources, spouse),
                countable_resources,
            )
        # States may set a higher limit than the federal one, never a lower one.
        state_limit = p.asset.state_limit
        asset_limit = where(
            married,
            max_(p.asset.couple, state_limit.couple[state_code]),
            max_(p.asset.individual, state_limit.individual[state_code]),
        )
        if (
            np.any(state_code == "RI")
            and parameters(period).gov.states.ri.eohhs.msp.resource_reduction_applies
        ):
            # Deduct only qualifying payments made out of resources in the
            # eligibility month (210-RICR-40-00-3, resource reduction).
            expenses = max_(person("ri_msp_resource_reduction_expenses", period), 0)
            expenses = min_(expenses, personal_resources)
            expenses = where(married, person.marital_unit.sum(expenses), expenses)
            countable_resources = where(
                state_code == "RI", countable_resources - expenses, countable_resources
            )
        meets_asset_test = countable_resources <= asset_limit
        me = parameters(period).gov.states.me.dhhs.msp
        if np.any(state_code == "ME") and me.liquid_asset_limit.individual:
            # The 2014–23 Maine test counts cash accounts, stocks and bonds.
            # One savings disregard applies to the co-resident couple.
            year = period.this_year
            spouse = _ssi_spouse_index(person, year)
            couple = spouse >= 0
            bank = max_(person("bank_account_assets", year), 0)
            interest_bearing = min_(
                max_(person("me_msp_interest_bearing_bank_assets", year), 0), bank
            )
            liquid = (
                bank
                + max_(person("stock_assets", year), 0)
                + max_(person("bond_assets", year), 0)
            )
            family_liquid = liquid + msp_spouse_value(liquid, spouse)
            family_savings = interest_bearing + msp_spouse_value(
                interest_bearing, spouse
            )
            savings = parameters(period).gov.states.me.dhhs.medicaid.savings_exclusion
            disregard = where(couple, savings.couple, savings.individual)
            limit = where(
                couple, me.liquid_asset_limit.couple, me.liquid_asset_limit.individual
            )
            meets_asset_test = where(
                state_code == "ME",
                family_liquid - min_(family_savings, disregard) <= limit,
                meets_asset_test,
            )
        return where(asset_test_applies, meets_asset_test, True)
