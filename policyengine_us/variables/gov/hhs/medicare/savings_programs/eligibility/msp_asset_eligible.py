from policyengine_us.model_api import *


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
        asset_test_applies = p.asset.applies[state_code].astype(bool)
        # If asset test doesn't apply, everyone is asset-eligible
        year = period.this_year
        personal_resources = person("ssi_countable_resources", year)
        california = state_code == "CA"
        if np.any(california & asset_test_applies):
            simulation = person.simulation
            resources = simulation.tax_benefit_system.variables[
                "ssi_countable_resources"
            ]
            if (
                resources.adds == "gov.ssa.ssi.eligibility.resources.countable"
                and resources.get_formula(year) is None
                and resources.subtracts is None
                and not resources.is_neutralized
                and not has_input_for_period(
                    simulation, "ssi_countable_resources", year
                )
            ):
                # California's higher limits can expose a full cent of
                # drift in the stored sum. Recover cents before summing.
                precise_resources = np.zeros(person.count)
                for source in parameters(
                    year
                ).gov.ssa.ssi.eligibility.resources.countable:
                    precise_resources += round_to_cents(person(source, year))
                personal_resources = where(
                    california, precise_resources, personal_resources
                )
        married = person.spm_unit("spm_unit_is_married", year)
        # Inputs are stored as float32, so compare whole cents with the limit.
        countable_resources = round_to_cents(
            where(
                married,
                person.marital_unit.sum(personal_resources),
                personal_resources,
            )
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
