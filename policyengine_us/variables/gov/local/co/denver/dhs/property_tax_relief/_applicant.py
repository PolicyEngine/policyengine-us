def qualifies_by_age_or_disability(person, period, adult_age):
    """Test the payer and a spouse living with them."""
    qualifies = person("is_co_denver_dhs_elderly_disabled", period)
    together = ~person("is_separated", period) & ~person.marital_unit(
        "marital_unit_lived_apart", period
    )
    partner = qualifies & together
    head = person("is_tax_unit_head", period)
    spouse = person("is_tax_unit_spouse", period)
    joint = (head & person.tax_unit.any(partner & spouse)) | (
        spouse & person.tax_unit.any(partner & head)
    )

    # Separate returns can leave only the family's marriage indicator.
    adult_head = head & (person("age", period) >= adult_age)
    family = person.family
    separate = (
        family("is_married", period)
        & ~family.any(spouse)
        & (family.sum(adult_head) == 2)
        & adult_head
        & family.any(partner & adult_head)
    )
    return qualifies | (
        together & (person.marital_unit.any(partner) | joint | separate)
    )
