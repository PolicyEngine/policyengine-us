from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    with_magi_roles,
)


def filer_benefits(person, roles, period):
    """Reconcile net return benefits with the taxable share already in AGI."""
    name = "filer_tax_exempt_social_security"
    # With the completed roles the return nets both spouses' benefits and
    # repayments. A supplied return addition, including zero, takes precedence.
    addition = roles.tax_unit(name, period)
    if roles is person:
        return addition

    filer = person("is_aca_filer", period)
    dependent = person("is_tax_unit_dependent", period)
    if has_input_for_period(person.simulation, "adjusted_gross_income", period):
        # A lone inferred filer may report only their personal addition.
        if not has_input_for_period(person.simulation, name, period):
            missing = (
                roles.tax_unit("tax_unit_social_security_for_taxability", period) == 0
            )
            return where(
                filer & dependent & (person.tax_unit.sum(filer) == 1) & missing,
                person("dependent_tax_exempt_social_security", period),
                addition,
            )
        return addition

    # Only computed AGI needs its original taxable share reconciled.
    changed = person.tax_unit.any(filer != ~dependent)
    original = person.tax_unit.sum(filer * person("taxable_social_security", period))
    corrected = roles.tax_unit("tax_unit_taxable_social_security", period)
    return addition + where(changed, corrected - original, 0)


def magi_additions(person, period, parameters):
    """Each member's additions, with return amounts shared by the filers."""
    roles = with_magi_roles(person, period)
    personal = 0
    joint = 0
    for name in parameters(period).gov.hhs.medicaid.income.modification:
        variable = person.entity.get_variable(name, check_existence=True)
        if variable.entity.is_person:
            amount = roles(name, period)
            if name == "dependent_tax_exempt_social_security":
                amount = amount * ~person("is_aca_filer", period)
            personal = personal + amount
        else:
            if name == "filer_tax_exempt_social_security":
                joint = joint + filer_benefits(person, roles, period)
            else:
                joint = joint + roles.tax_unit(name, period)
    return personal + joint * filer_share(roles, period, person.filled_array(0.0))


class medicaid_magi_person(Variable):
    value_type = float
    entity = Person
    label = "Person-level Medicaid MAGI"
    unit = USD
    documentation = (
        "Each person's MAGI-based income: their Medicaid AGI plus the MAGI "
        "additions. A person-level addition, such as tax-exempt interest, is "
        "the person's own. MAGI filers, including inferred spouses, share "
        "return additions equally and net their Social Security together. "
        "Dependents count only their own additions. A person's loss can "
        "offset another member's income before the household floor."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_14_G",
        "https://www.law.cornell.edu/uscode/text/26/36B#d_2",
        "https://www.law.cornell.edu/cfr/text/42/435.603#e",
    )

    def formula(person, period, parameters):
        agi = person("medicaid_adjusted_gross_income_person", period)
        return agi + magi_additions(person, period, parameters)
