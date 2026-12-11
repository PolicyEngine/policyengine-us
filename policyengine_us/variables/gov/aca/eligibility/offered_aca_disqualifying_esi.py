from policyengine_us.model_api import *


class offered_aca_disqualifying_esi(Variable):
    value_type = bool
    entity = Person
    label = "Person is offered ACA disqualifying esi"
    documentation = (
        "Whether an offer of affordable, minimum-value employer coverage bars "
        "the person from the premium tax credit. The person's own offer "
        "(offered_esi) bars them when the plan provides minimum value and "
        "their self-only required contribution does not exceed the required "
        "contribution percentage of their tax unit's household income "
        "(aca_magi). A tax unit head's or spouse's offer that also covers "
        "the family bars every other member of the tax unit when its family "
        "required contribution does not exceed that amount. A dependent's own "
        "family offer does not bar the head or spouse. One affordable offer is "
        "enough. Without offer inputs this is false; a supplied value "
        "overrides the formula. Not modeled: the Exchange affordability safe "
        "harbor, wellness incentives, HRA contributions, plan years that "
        "differ from the calendar year, and part-year offers."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/36B#c_2_C",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(i)(A)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(v)(A)(1)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(v)(A)(2)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(v)(A)(8)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(vi)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.aca
        threshold = p.esi_affordability_percentage * person.tax_unit("aca_magi", period)
        offered = person("offered_esi", period) & person(
            "esi_provides_minimum_value", period
        )
        self_only_contribution = person("esi_self_only_required_contribution", period)
        own_offer_bars = offered & (self_only_contribution <= threshold)
        family_contribution = person("esi_family_required_contribution", period)
        family_offer_bars = (
            offered
            & person("esi_family_coverage_offered", period)
            & person("is_tax_unit_head_or_spouse", period)
            & (family_contribution <= threshold)
        )
        # The employee is not a related individual under their own offer.
        other_family_offers = person.tax_unit.sum(family_offer_bars) - family_offer_bars
        return own_offer_bars | (other_family_offers > 0)
