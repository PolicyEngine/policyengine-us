from policyengine_us.model_api import *


class ga_power_iqd_countable_income(Variable):
    value_type = float
    entity = Household
    definition_period = YEAR
    label = "Georgia Power IQD countable income"
    unit = USD
    reference = (
        "https://www.georgiapower.com/content/dam/georgia-power/pdfs/tariffs/iqd.pdf",
        "https://psc.ga.gov/search/facts-document/?documentId=217284",
        "https://www.georgiapower.com/iqportal",
    )
    defined_for = StateCode.GA

    def formula(household, period, parameters):
        p = parameters(period).gov.states.ga.psc.iqd.eligibility
        person = household.members
        # The rider and the Commission's order say only "combined income".
        # Georgia Power asks for proof of the gross amount of each source, and
        # the Georgia LIHEAP list this follows floors each source at zero. So a
        # loss in one source does not offset another source or another
        # member's income.
        income = 0
        for source in p.income_sources:
            if household.entity.get_variable(source).entity.is_person:
                amount = household.sum(max_(person(source, period), 0))
            else:
                # tanf is paid to the SPM unit and cannot be negative.
                amount = add(household, period, [source])
            income = income + amount
        return income
