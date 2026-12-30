from importlib import import_module

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ri.eohhs.msp._resources import (
    ri_msp_resource_test,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_value,
    msp_spouses_are_individuals,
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
        "https://www.law.cornell.edu/cfr/text/20/416.1205",
        "https://www.ecfr.gov/current/title-42/section-435.602#p-435.602(a)(2)(iii)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicare.savings_programs.eligibility
        state_code = person.household("state_code_str", period)
        # Check if asset test applies (some states have eliminated it)
        asset_test_applies = p.asset.applies[state_code]
        # If asset test doesn't apply, everyone is asset-eligible
        personal_resources = person("ssi_countable_resources", period.this_year)
        # SSI's resource rules (42 U.S.C. 1396d(p)(1)(C), 1382b) count a
        # spouse's resources and the couple limit only for a person's own
        # spouse (20 CFR 416.1202, 416.1205), not for anyone who shares an SPM
        # unit with a married couple.
        # Spouses whom a care home separates count their own resources alone.
        spouse = _ssi_spouse_index(person, period.this_year)
        married = (
            person.marital_unit.nb_persons() == 2
        ) & ~msp_spouses_are_individuals(person, period, spouse)
        countable_resources = where(
            married,
            person.marital_unit.sum(personal_resources),
            personal_resources,
        )
        if (
            np.any(state_code == "IN")
            and parameters(period).gov.states["in"].fssa.msp.community_resource_budget
        ):
            in_spouse = in_msp_spouse(person, period)
            married = where(state_code == "IN", in_spouse >= 0, married)
            countable_resources = where(
                state_code == "IN",
                personal_resources + msp_spouse_value(personal_resources, in_spouse),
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
        ri = parameters(period).gov.states.ri.eohhs.msp
        if np.any(state_code == "RI") and ri.uses_tier_resource_deeming:
            meets_asset_test = where(
                state_code == "RI",
                ri_msp_resource_test(person, period, parameters, True),
                meets_asset_test,
            )
        me = parameters(period).gov.states.me.dhhs.msp
        if np.any(state_code == "ME") and me.liquid_asset_limit.individual:
            limit = where(
                spouse >= 0,
                me.liquid_asset_limit.couple,
                me.liquid_asset_limit.individual,
            )
            meets_asset_test = where(
                state_code == "ME",
                person("me_msp_countable_liquid_assets", period) <= limit,
                meets_asset_test,
            )
        return where(asset_test_applies, meets_asset_test, True)
