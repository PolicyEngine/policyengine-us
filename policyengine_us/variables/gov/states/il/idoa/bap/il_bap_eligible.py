from policyengine_us.model_api import *


class il_bap_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for the Illinois Chicago Department of Aging Benefit Access Program (BAP)"
    definition_period = YEAR
    defined_for = StateCode.IL
    reference = (
        "https://ilaging.illinois.gov/benefitsaccess.html",
        "https://ilga.gov/legislation/ilcs/fulltext?DocName=032000250K3.07",
        "https://ilga.gov/legislation/ilcs/fulltext?DocName=032000250K3.05",
        "https://ilga.gov/legislation/ilcs/fulltext?DocName=032000250K3.06",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.idoa.bap
        age = person("age", period)

        senior = age >= p.senior_age_threshold
        # AGI already includes taxable Social Security (320 ILCS 25/3.07(D)).
        untaxed = person("social_security", period) - person(
            "taxable_social_security", period
        )
        # AGI holds no railroad benefits in the model, so all of them are added
        # (25/3.07(E)).
        railroad = person("railroad_benefits", period)
        income = person("adjusted_gross_income_person", period) + untaxed + railroad

        # Count minors and qualified residents throughout the home, even
        # across SPM units. Only the latter's income is excluded (3.05-3.06).
        additional_resident = person("is_il_bap_qualified_additional_resident", period)
        child = person("is_child", period)
        shared = child | additional_resident
        size = person.household.sum(shared)
        household_income = person.household.sum(income * (child & ~additional_resident))

        # The remaining adults on the claimant's return are the claimant,
        # spouse and adult dependents. A dependent's own claim does not
        # bring in the filer who claims them.
        adult = ~shared
        dependent = person("is_tax_unit_dependent", period)
        size = size + where(dependent, adult, person.tax_unit.sum(adult))
        adult_income = income * adult
        household_income = household_income + where(
            dependent, adult_income, person.tax_unit.sum(adult_income)
        )

        # Include a spouse filing separately without counting a joint filer twice.
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        couple = person.marital_unit
        separate = (couple.nb_persons() == 2) & (
            couple.min(tax_unit) != couple.max(tax_unit)
        )
        size = size + separate * (couple.sum(adult) - adult)
        household_income = household_income + separate * (
            couple.sum(adult_income) - adult_income
        )
        capped_size = min_(size, 3).astype(int)
        income_limit = p.income_limit[capped_size]
        # 320 ILCS 25/4(a-5) requires income strictly below the limit.
        income_eligible = household_income < income_limit
        eligible_senior = senior & income_eligible

        disabled = person("is_permanently_and_totally_disabled", period)
        disabled_age = age >= p.disabled
        eligible_disabled = disabled & disabled_age & income_eligible

        # An additional resident files no separate claim (25/3.05a).
        return (eligible_senior | eligible_disabled) & ~additional_resident
