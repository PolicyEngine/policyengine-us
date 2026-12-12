from importlib import import_module

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_value,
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
        meets_asset_test = countable_resources <= asset_limit
        return where(asset_test_applies, meets_asset_test, True)
