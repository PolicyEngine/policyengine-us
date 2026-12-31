from policyengine_us.model_api import *


class wi_homestead_property_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin homestead credit property tax amount"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.wi.gov/TaxForms2021/2021-ScheduleH.pdf#page=2",
        "https://www.revenue.wi.gov/TaxForms2022/2022-ScheduleH.pdf#page=2",
        # Wis. Stat. 71.52(4), (7) and (8)
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/viii/52",
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/viii/53/2/d",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        # Property taxes on a homestead the claimant or a household member
        # owns (71.52(7)) and rent the claimant and household pay (71.52(8)).
        # The household is the claimant and spouse (71.52(4)), so a
        # dependent's property taxes and rent do not count.
        # A dependent age 62 or older may file a separate claim under
        # 71.53(2)(d). This tax-unit model does not represent that separate
        # claim, so their taxes and rent are not credited to anyone here.
        ptax_owner = tax_unit_non_dep_add(tax_unit, period, ["real_estate_taxes"])
        p = parameters(period).gov.states.wi.tax.income.credits.homestead.property_tax
        person = tax_unit.members
        with_heat = person("wi_property_tax_credit_rent_with_heat", period)
        without_heat = person("wi_property_tax_credit_rent_without_heat", period)
        # Schedule H lines 14a-14d. One kind alone counts if it covers
        # the person's total rent to the cent. Otherwise estimate from rent.
        complete = (with_heat >= 0) & (without_heat >= 0)
        rent = person("rent", period)
        stated_rent = np.round(rent, 2)
        only_without_heat = (with_heat == -1) & (without_heat >= 0)
        only_with_heat = (without_heat == -1) & (with_heat >= 0)
        covers_rent = (only_without_heat & (without_heat >= stated_rent)) | (
            only_with_heat & (with_heat >= stated_rent)
        )
        rent_tax = where(
            complete | covers_rent,
            max_(with_heat, 0) * p.rent_ratio
            + max_(without_heat, 0) * p.rent_ratio_without_heat,
            rent * p.rent_ratio,
        )
        dependent = person("is_tax_unit_dependent", period)
        return ptax_owner + tax_unit.sum(where(dependent, 0, rent_tax))
