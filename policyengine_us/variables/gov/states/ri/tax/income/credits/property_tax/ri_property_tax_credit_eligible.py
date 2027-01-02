from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


class ri_property_tax_credit_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Rhode Island property tax credit eligibility before claimant selection"
    definition_period = YEAR
    reference = (
        "http://webserver.rilin.state.ri.us/Statutes/TITLE44/44-33/44-33-3.htm",  # (1) & (2) determines age and disability eligibility
        "https://tax.ri.gov/sites/g/files/xkgbur541/files/2022-01/2021-ri-1040h_w.pdf#page=1",
        "https://tax.ri.gov/sites/g/files/xkgbur541/files/2026-01/2025%201040H_w.pdf#page=3",
    )
    defined_for = StateCode.RI
    documentation = (
        "For a filer or spouse under 65, enter the benefit in "
        "social_security_disability. A positive amount qualifies that person "
        "under R.I. Gen. Laws 44-33-3(2) even without is_disabled. "
        "If the amount is omitted or repayments offset it, enter cumulative "
        "months_receiving_social_security_disability for the prior year and "
        "claim year. An increase establishes receipt, as does a count above "
        "the possible months from entitlement through last December. is_disabled alone "
        "is insufficient."
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ri.tax.income.credits.property_tax
        person = tax_unit.members
        candidate = person("ri_property_tax_qualifying_filer", period)
        taxes = person("real_estate_taxes", period)
        rent = person("rent", period)
        # A dependent can pay rent for the home leased by the claimant.
        # With no costs, preserve the eligibility test alone (no credit is due).
        rents = tax_unit.sum(rent) > max_(
            tax_unit("ri_rent_outside_homestead", period), 0
        )
        no_costs = ~tax_unit.any((taxes > 0) | (rent > 0))
        owner = tax_unit("ri_property_tax_qualifying_owner", period)
        has_candidate = owner | (tax_unit.any(candidate) & (rents | no_costs))
        household_income = tax_unit("ri_property_tax_household_income", period)
        income_threshold = p.rate.one_person.thresholds[-1]
        # Test each return before comparing positive claims within a household.
        return has_candidate & (household_income <= income_threshold)


class ri_property_tax_qualifying_owner(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Qualifying Rhode Island filer with homestead property tax"
    definition_period = YEAR
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-3.htm"
    defined_for = StateCode.RI

    def formula(tax_unit, period, parameters):
        # Section 44-33-3(1), (8). Either co-owner can pay the bill.
        # Tax is annual. A sale before December does not erase earlier ownership.
        person = tax_unit.members
        share = "medicaid_ltss_home_ownership_share"
        months = period.get_subperiods(MONTH)
        stated = np.logical_or.reduce([reported(person, share, m) for m in months])
        peak = np.maximum.reduce([person(share, m) for m in months])
        # Assume a blank share is shared only if neither spouse owns the whole home.
        filer = person("is_tax_unit_head_or_spouse", period)
        full = tax_unit.any(filer & (peak >= 1))
        owns = (peak > 0) | (~stated & ~tax_unit.project(full))
        qualifying = person("ri_property_tax_qualifying_filer", period)
        outside = tax_unit("ri_property_tax_outside_homestead", period)
        taxes = tax_unit.sum(person("real_estate_taxes", period))
        return tax_unit.any(qualifying & owns) & (taxes > max_(outside, 0))


class ri_property_tax_qualifying_filer(Variable):
    value_type = bool
    entity = Person
    label = (
        "Filer meeting Rhode Island property tax age, disability and dependency tests"
    )
    definition_period = YEAR
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-3.htm"
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ri.tax.income.credits.property_tax
        # R.I. Gen. Laws 44-33-3: the claimant is a homeowner or renter aged
        # 65 or older or disabled, and "shall not mean or include any person
        # claimed as a dependent by any taxpayer". Members of a household choose who
        # claims, so either spouse may be the claimant, but the age or
        # disability and the dependency test belong to the same person.
        filer = person("is_tax_unit_head_or_spouse", period)
        age_eligible = person("age", period) >= p.age_threshold
        # 44-33-3(2): "'Disabled' means those persons who are receiving a social
        # security disability benefit."
        disability_benefit = person("social_security_disability", period) > 0
        # A cumulative count alone could describe benefits that have ended.
        # Count from the entitlement month through the preceding December.
        # The January default gives the largest possible duration for a year.
        months = "months_receiving_social_security_disability"
        prior = period.last_year
        observed = reported(person, months, period)
        if observed.any():
            current = person(months, period)
            start = person("social_security_disability_entitlement_year", period)
            month = person("social_security_disability_entitlement_month", period)
            years = period.start.year - start
            prior_limit = max_(12 * years - month + 1, 0)
            dated = (start > 0) & (years >= 0) & (current > prior_limit)
            increase = reported(person, months, prior) & (
                current > person(months, prior)
            )
            disability_benefit |= observed & (dated | increase)
        # A disabled widow's or a disabled grown child's benefit is entered as
        # another kind, and a total can be entered without its kind. Whether SSI
        # counts isn't settled, so a disabled person on SSI stays a claimant.
        # Another person's entered total can leave this person's total at
        # zero (policyengine-core#810), so also check the benefits directly.
        other_kinds = ["social_security_dependents", "social_security_survivors"]
        other_benefit = (add(person, period, other_kinds) > 0) | (
            person("social_security", period)
            > person("social_security_retirement", period)
        )
        on_ssi = any_month(person, period, ["ssi", "receives_ssi"])
        disabled = disability_benefit | (
            person("is_disabled", period) & (other_benefit | on_ssi)
        )
        claimed = person("claimed_as_dependent_on_another_return", period)
        return filer & (age_eligible | disabled) & ~claimed
