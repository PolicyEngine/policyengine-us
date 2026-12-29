from policyengine_core.periods import period as to_period
from policyengine_us.model_api import *


# Add the reported components in double precision before applying any loss
# floor. Keep each aggregate as an independent input and reform boundary.
SOURCE_PARTS = {
    "employment_income": (
        "employment_income_before_lsr",
        "employment_income_behavioral_response",
        "employer_payroll_tax_fixed_employer_cost_change",
    ),
    "interest_income": ("taxable_interest_income", "tax_exempt_interest_income"),
    "dividend_income": ("ordinary_dividend_income",),
    "ordinary_dividend_income": (
        "qualified_dividend_income",
        "non_qualified_dividend_income",
    ),
    "pension_income": ("taxable_pension_income", "tax_exempt_pension_income"),
    "military_retirement_income": (
        "military_retirement_pay",
        "military_retirement_pay_survivors",
    ),
    "social_security": (
        "social_security_dependents",
        "social_security_disability",
        "social_security_retirement",
        "social_security_survivors",
    ),
    "retirement_distributions": (
        "taxable_retirement_distributions",
        "tax_exempt_retirement_distributions",
    ),
    "taxable_retirement_distributions": (
        "taxable_ira_distributions",
        "taxable_401k_distributions",
        "taxable_sep_distributions",
        "taxable_403b_distributions",
        "keogh_distributions",
    ),
    "tax_exempt_retirement_distributions": (
        "tax_exempt_ira_distributions",
        "tax_exempt_401k_distributions",
        "tax_exempt_sep_distributions",
        "tax_exempt_403b_distributions",
    ),
    "total_self_employment_income": (
        "self_employment_income",
        "sstb_self_employment_income",
    ),
    "self_employment_income": (
        "self_employment_income_before_lsr",
        "self_employment_income_behavioral_response",
    ),
    "sstb_self_employment_income": (
        "sstb_self_employment_income_before_lsr",
        "sstb_self_employment_income_behavioral_response",
    ),
    "school_meal_net_rental_income": ("rental_income", "farm_rent_income"),
    "partnership_s_corp_income": ("partnership_income", "s_corp_income"),
}


# From this amount up, 32-bit amounts are more than a cent apart.
NO_CENTS_AT_32_BITS = 2**17


def to_the_cent(amount):
    """Return stored 32-bit amounts at 64 bits, rounded to the nearest cent.

    From $131,072 up, an amount stays as stored. Rounding it could add a cent.
    """
    amount = np.asarray(amount, dtype=np.float64)
    return where(np.abs(amount) < NO_CENTS_AT_32_BITS, np.round(amount, 2), amount)


def _entered_totals(person, source, period):
    """Separate a supplied total, including zero, from Core's padding."""
    simulation = person.simulation
    if not has_input_for_period(simulation, source, period):
        return np.zeros(person.count, dtype=bool)
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    entries = []
    for record in situation.get("people", {}).values():
        value = record.get(source)
        if isinstance(value, dict):
            entries.append(
                any(
                    to_period(key) == period and v is not None
                    for key, v in value.items()
                )
            )
        else:
            entries.append(value is not None)
    if any(entries) and person.count % len(entries) == 0:
        return np.tile(entries, person.count // len(entries))
    # Dataset columns and array inputs cover the entire population.
    return np.ones(person.count, dtype=bool)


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
    parts = SOURCE_PARTS.get(source)
    if not parts:
        return to_the_cent(stored)
    entered = _entered_totals(person, source, period)
    if entered.all():
        return to_the_cent(stored)
    if reform_changed_variable(system, source, period):
        return np.asarray(stored, dtype=np.float64)
    total = np.zeros_like(stored, dtype=np.float64)
    for part in parts:
        total += source_to_the_cent(person, part, period)
    return where(entered, to_the_cent(stored), total)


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
        for source in p.sources:
            if source != "tanf":
                amount = spm_unit.sum(
                    source_to_the_cent(spm_unit.members, source, period)
                )
            else:
                amount = to_the_cent(add(spm_unit, period, [source]))
            income = income + amount
        # State supplements can be person or SPM-unit benefits.
        for source in p.state_supplement_sources:
            income = income + to_the_cent(add(spm_unit, period, [source]))
        # Treat each person's net loss in each business, rental or
        # pass-through source as zero.
        for source in p.business_sources:
            amount = source_to_the_cent(spm_unit.members, source, period)
            income = income + spm_unit.sum(max_(amount, 0))
        return income
