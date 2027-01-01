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
        "the family (esi_family_coverage_offered) bars every other member of "
        "the tax unit who may enroll in it (esi_family_coverage_eligible) "
        "when the employee's required contribution does not exceed that "
        "amount: the family coverage contribution for taxable years beginning "
        "after 2022, and the self-only contribution before then. A "
        "dependent's own family offer does not bar the head or spouse. One "
        "affordable offer is enough. Without offer inputs this is false. "
        "This value is calculated, so a supplied value replaces the "
        "calculation only for the periods it is supplied for; it does not "
        "carry forward to later years. A supplied value also applies to "
        "every person in the simulation in that period, and people without "
        "one get false, so do not mix a supplied value with the offer "
        "inputs. Not modeled: the Exchange affordability safe harbor, "
        "wellness incentives, HRA contributions, plan years that differ from "
        "the calendar year, and part-year offers."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/36B#c_2_C",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(i)(A)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(v)(A)(1)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(v)(A)(2)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(v)(A)(8)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(vi)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(e)(5)",
        # 2022 edition: related individuals tested on the self-only contribution
        "https://www.govinfo.gov/content/pkg/CFR-2022-title26-vol1/pdf/CFR-2022-title26-vol1-sec1-36B-2.pdf#page=5",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.aca

        # Recover whole cents before comparing. Cross-multiply by the rate's
        # basis-point denominator so equality survives binary rounding.
        def cents(amount):
            return np.rint(amount.astype(np.float64) * 100)

        income = cents(person.tax_unit("aca_magi", period))
        basis_points = np.rint(np.float64(p.esi_affordability_percentage) * 10_000)
        threshold = income * basis_points
        offered = person("offered_esi", period) & person(
            "esi_provides_minimum_value", period
        )
        self_only_contribution = person("esi_self_only_required_contribution", period)
        own_offer_bars = offered & (cents(self_only_contribution) * 10_000 <= threshold)
        if p.esi_family_contribution_applies_to_related_individuals:
            related_contribution = person("esi_family_required_contribution", period)
        else:
            related_contribution = self_only_contribution
        family_offer_bars = (
            offered
            & person("esi_family_coverage_offered", period)
            & person("is_tax_unit_head_or_spouse", period)
            & (cents(related_contribution) * 10_000 <= threshold)
        )
        # The employee is not a related individual under their own offer.
        other_family_offers = person.tax_unit.sum(family_offer_bars) - family_offer_bars
        related_individual_bars = person("esi_family_coverage_eligible", period) & (
            other_family_offers > 0
        )
        return own_offer_bars | related_individual_bars
