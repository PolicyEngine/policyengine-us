from policyengine_us.model_api import *


class la_non_refundable_school_readiness_credit_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "Louisiana non-refundable school readiness tax credit (potential)"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://legis.la.gov/Legis/Law.aspx?d=453233",
        "https://revenue.louisiana.gov/individuals/general-resources/school-readiness-credit/",
    )
    defined_for = StateCode.LA

    def formula_2021(tax_unit, period, parameters):
        person = tax_unit.members
        p = parameters(period).gov.states.la.tax.income.credits.school_readiness
        child_care_credit = tax_unit("la_non_refundable_cdcc_potential", period)
        eligible_child = person("la_school_readiness_credit_eligible_child", period)
        quality_rating = person("la_quality_rating_of_child_care_facility", period)
        child_credit = tax_unit.project(child_care_credit) * p.rate.calc(quality_rating)
        return tax_unit.sum(eligible_child * child_credit)
