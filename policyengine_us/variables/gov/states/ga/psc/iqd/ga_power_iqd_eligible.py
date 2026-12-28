from policyengine_us.model_api import *


class ga_power_iqd_eligible(Variable):
    value_type = bool
    entity = Household
    definition_period = MONTH
    label = "Eligible for the Georgia Power Income-Qualified Discount"
    reference = (
        "https://www.georgiapower.com/content/dam/georgia-power/pdfs/tariffs/iqd.pdf",
        "https://www.georgiapower.com/residential/assistance/income-qualified-discount.html",
        "https://www.georgiapower.com/news-hub/press-releases/georgia-power-expands-income-qualified-discount-to-assist-thousands.html",
        "https://psc.ga.gov/search/facts-document/?documentId=217284",
    )
    defined_for = StateCode.GA

    def formula(household, period, parameters):
        p = parameters(period).gov.states.ga.psc.iqd
        if not p.in_effect:
            return False
        # Not modeled: the rider's seven residential rate schedules,
        # certification by the company and the primary residence requirement.
        # Enrollment is not limited either. In the Commission's order (item
        # 16) the company agreed to add up to 96,000 customers over three
        # years, about 32,000 a year; here every eligible household receives
        # the discount.
        # An unspecified provider is treated as a Georgia Power account.
        provider = household("ga_power_iqd_electricity_provider", period.this_year)
        georgia_power_customer = provider != provider.possible_values.OTHER
        # The account must be individually metered and in the customer's name.
        # tenant_pays_utilities approximates this.
        has_own_account = household("tenant_pays_utilities", period.this_year)
        # The rider applies the age and benefit tests to the customer, the
        # account holder. The model has no account holder input, so any tax
        # unit head or spouse in the household stands in. This is wider than
        # the rider where such a person is not on the account, and narrower
        # where the account holder is a dependent. A person supplied or
        # inferred as a dependent does not qualify the household; with no
        # roles supplied, the oldest adult in a tax unit is inferred as head.
        person = household.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        age = person("age", period.this_year)
        is_senior = age >= p.eligibility.age_threshold
        has_senior = household.any(head_or_spouse & is_senior)
        income_eligible = household("ga_power_iqd_income_eligible", period)
        senior_route = has_senior & income_eligible
        receives_ssdi = person("social_security_disability", period) > 0
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        receives_benefit = receives_ssdi | receives_ssi
        benefit_route = household.any(head_or_spouse & receives_benefit)
        # receives_housing_assistance approximates Housing Choice Voucher
        # participation; the model has no voucher input. Public housing is a
        # separate program, so a public housing household does not qualify
        # through this route.
        receives_housing_assistance = (
            add(household, period.this_year, ["receives_housing_assistance"]) > 0
        )
        in_public_housing = household("is_in_public_housing", period.this_year)
        voucher_route = receives_housing_assistance & ~in_public_housing
        qualifies = senior_route | benefit_route | voucher_route
        return georgia_power_customer & has_own_account & qualifies
