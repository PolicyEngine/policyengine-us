from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_requalifying import read_at_claim_start
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)


class oh_ui_dependents_count(Variable):
    value_type = int
    entity = Person
    label = "Ohio unemployment insurance dependents count"
    unit = "dependent"
    definition_period = YEAR
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-4141.30",
        "https://dam.assets.ohio.gov/image/upload/jfs.ohio.gov/EBS/Programs%20Rules%20and%20Resources/OUIO/Dependency_Status_Final.pdf#page=2",
    )
    defined_for = StateCode.OH

    def formula(person, period, parameters):
        p = parameters(period).gov.states.oh.odjfs.unemployment_insurance
        tax_unit = person.tax_unit
        # § 4141.30(E)(1): use tax-unit dependent status to approximate
        # children receiving majority support at the start of a claim.
        # Disability waives the age limit only for a child.
        dependent = tax_unit.members("is_tax_unit_dependent", period)
        is_child = dependent & ~fails_child_relationship_test(person, period)
        disabled = tax_unit.members("is_permanently_and_totally_disabled", period)
        age = tax_unit.members("age", period)

        def children_at(age):
            meets_age_test = (age < p.dependents.child_age_limit) | disabled
            return tax_unit.sum(is_child & meets_age_test)

        # The age limit applies on the day the benefit year begins. For a claim
        # from the year before, read the age reached by the end of that year.
        start_day = person("unemployment_insurance_benefit_year_start_day", period)
        children = where(start_day < 0, children_at(age - 1), children_at(age))
        is_parent = person("is_tax_unit_head", period) | person(
            "is_tax_unit_spouse", period
        )
        dependent_children = where(is_parent, children, 0)

        # § 4141.30(E)(2): cohabiting spouse with weekly income no greater
        # than one-fourth of claimant AWW. Annual market income / 52
        # approximates the spouse's income in the prior 90 days and
        # low income proxies majority support by the claimant.
        marital_unit = person.marital_unit
        annual_income = person("market_income", period)
        spouse_weekly_income = (marital_unit.sum(annual_income) - annual_income) / 52
        average_weekly_wage = person("oh_ui_average_weekly_wage", period)
        dependent_spouse = (marital_unit.nb_persons() == 2) & (
            spouse_weekly_income
            <= average_weekly_wage * p.dependents.spouse_income_share
        )
        dependents = dependent_children + dependent_spouse

        # § 4141.30(E)(3): only one spouse may qualify above class A if
        # benefit years overlap. Treat two eligible claimants with positive
        # weeks unemployed in the same model year as overlapping. Allocate
        # the dependency preference to the claimant with greater AWW
        # (member order breaks ties) among those genuinely benefiting.
        uncapped_wba = np.floor(average_weekly_wage * p.wba.replacement_rate)

        def exceeds_class_a(tree):
            wba = tree.gov.states.oh.odjfs.unemployment_insurance.wba
            return uncapped_wba > wba.max_amount_class_a

        claims_with_preference = (
            person("oh_ui_monetarily_eligible", period)
            & (person("weeks_unemployed", period) > 0)
            & (dependents > 0)
            & read_at_claim_start(
                person, period, parameters, "2024-12-29", exceeds_class_a
            )
        )
        preferred = (
            person.get_rank(marital_unit, -average_weekly_wage, claims_with_preference)
            == 0
        )
        return where(claims_with_preference & ~preferred, 0, dependents)
