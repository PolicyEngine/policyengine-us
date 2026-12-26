from policyengine_us.model_api import *


def to_the_cent(amount):
    """Return stored 32-bit amounts at 64 bits, rounded to the nearest cent."""
    return np.round(np.asarray(amount, dtype=np.float64), 2)


class school_meal_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Countable income for school meals"
    documentation = "SPM unit's countable income for school meal program"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-245.6#p-245.6(a)(5)(ii)",
        # PDF pages 27-29, 31-32.
        "https://opi.mt.gov/Portals/182/Page%20Files/School%20Nutrition/Meal%20Eligibility/Forms%20and%20Policy/2017eligibilitymanual.pdf#page=27",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.usda.school_meals.income
        # Round each person's amounts to the cent before adding them, so that
        # members' cents add up to an income exactly at a limit.
        income = 0
        for source in [*p.sources, *p.state_supplement_sources]:
            if spm_unit.entity.get_variable(source).entity.is_person:
                amount = spm_unit.sum(to_the_cent(spm_unit.members(source, period)))
            else:
                amount = to_the_cent(add(spm_unit, period, [source]))
            income = income + amount
        # Treat each person's net loss in each business, rental or
        # pass-through source as zero.
        for source in p.business_sources:
            amount = to_the_cent(spm_unit.members(source, period))
            income = income + spm_unit.sum(max_(amount, 0))
        return income
