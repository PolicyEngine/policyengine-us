from policyengine_us.model_api import *


class basic_income_person(Variable):
    value_type = float
    entity = Person
    label = "Person-level basic income"
    unit = USD
    documentation = (
        "Each person's share of the tax unit's basic_income. Person-level "
        "components (flat, by-age with marriage bonus, and disability) stay "
        "with the recipient, while tax-unit-level components (FPG share or "
        "a direct tax-unit basic_income override) are allocated across filers "
        "via filer_share. Scaled proportionally when phase-in, phase-out, or "
        "eligibility reduces total basic_income below the sum of person "
        "components, so tax_unit.sum(basic_income_person) equals basic_income."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        p = parameters(period).gov.contrib.ubi_center.basic_income
        age = person("age", period)
        amount_by_age = p.amount.person.by_age.calc(age)
        married = person.family("is_married", period)
        applicable_by_age = where(
            married,
            amount_by_age * (1 + p.amount.person.marriage_bonus),
            amount_by_age,
        )
        disabled = person("is_ssi_disabled", period) | person("is_blind", period)
        person_raw = (
            p.amount.person.flat
            + applicable_by_age
            + disabled * p.amount.person.disability
        )

        tu_total = person.tax_unit("basic_income", period)
        tu_person_raw = person.tax_unit.sum(person_raw)
        share = filer_share(person, period, 0 * tu_total)
        return where(
            tu_person_raw > 0,
            where(
                tu_total < tu_person_raw,
                person_raw * (tu_total / where(tu_person_raw > 0, tu_person_raw, 1)),
                person_raw + max_(0, tu_total - tu_person_raw) * share,
            ),
            tu_total * share,
        )
