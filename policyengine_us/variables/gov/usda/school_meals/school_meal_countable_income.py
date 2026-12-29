from policyengine_us.model_api import *


# From this amount up, 32-bit amounts are more than a cent apart.
NO_CENTS_AT_32_BITS = 2**17


def to_the_cent(amount):
    """Return stored 32-bit amounts at 64 bits, rounded to the nearest cent.

    From $131,072 up, an amount stays as stored. Rounding it could add a cent.
    """
    amount = np.asarray(amount, dtype=np.float64)
    return where(np.abs(amount) < NO_CENTS_AT_32_BITS, np.round(amount, 2), amount)


def source_to_the_cent(person, source, period):
    """Return each person's amount from a source at 64 bits, to the cent.

    The engine adds the parts of a source, such as taxable and tax-exempt
    interest, at 32 bits, which can move the sum by a cent. So round each part
    by itself and add the rounded parts. A source that is itself an input is
    one amount. A sum that a reform changes stays as stored.
    """
    # Calculate the source before testing for an input: an input set later
    # drops only the values calculated after the source.
    stored = person(source, period)
    simulation = person.simulation
    system = simulation.tax_benefit_system
    variable = system.get_variable(source)
    if (
        not variable.adds
        or isinstance(variable.adds, str)
        or variable.subtracts
        or variable.defined_for is not None
        or has_input_for_period(simulation, source, period)
    ):
        return to_the_cent(stored)
    if reform_changed_variable(system, source, period):
        return np.asarray(stored, dtype=np.float64)
    return sum(source_to_the_cent(person, part, period) for part in variable.adds)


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
                amount = spm_unit.sum(
                    source_to_the_cent(spm_unit.members, source, period)
                )
            else:
                amount = to_the_cent(add(spm_unit, period, [source]))
            income = income + amount
        # Treat each person's net loss in each business, rental or
        # pass-through source as zero.
        for source in p.business_sources:
            amount = source_to_the_cent(spm_unit.members, source, period)
            income = income + spm_unit.sum(max_(amount, 0))
        return income
